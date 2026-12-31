"""W533 mm4 — CS 21 explainer chips, captions, recovery timeline, VideoObject.

Wave 533 (2026-12-29). ``site/case-studies/unified-kv-vulkan-inference-recovery.html``
shipped the 30s explainer shell (W136) but was the last case-study page with no
``id`` on its ``<video>``, no ``<track kind="captions">``, no ``.ve-chip`` chapter
strip, no ``chapter-jumps.js`` wiring and no ``VideoObject`` node. It gains a
five-stage root-cause recovery timeline (``#recovery-timeline``) in the CS 22
``.fo-timeline`` native-``<details>`` idiom. Provenance law: CS 21's committed
artifact is the README CS 21 row + the page's own Measured Results table, so
every number printed in the timeline must already exist in the pre-timeline
page text.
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
PAGE = SITE / "case-studies" / "unified-kv-vulkan-inference-recovery.html"
CSS = SITE / "style.css"
MANIFEST = SITE / "media" / "videos" / "manifest.json"
REGISTRY = SITE / "video-chapters.js"
JUMPS = SITE / "chapter-jumps.js"
README = ROOT / "README.md"

VIDEO_ID = "cs21-explainer"
VIDEO_KEY = "media/videos/unified-kv-vulkan-inference-recovery-30s.mp4"
SLUG = "unified-kv-vulkan-inference-recovery-30s"
TIMELINE_ID = "recovery-timeline"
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
        self.groups: list[dict] = []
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
        elif tag == "div" and "ve-chapters" in a.get("class", ""):
            self.groups.append(a)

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
    payload = json.loads(
        re.search(r"window\.__VIDEO_CHAPTERS__\s*=\s*(\{.*\})\s*;", src, re.S).group(1))
    return payload["videos"][VIDEO_KEY]


def ld_nodes() -> list[dict]:
    return [json.loads(b) for b in
            re.findall(r'<script type="application/ld\+json">(.*?)</script>', PAGE_HTML, re.S)]


ENTRY = manifest_entry()
BEATS = registry_beats()
TL_START = PAGE_HTML.index(f'<section class="fo-timeline" id="{TIMELINE_ID}"')
TL_END = PAGE_HTML.index("</section>", TL_START)
TL = PAGE_HTML[TL_START:TL_END]
PRE_TL = PAGE_HTML[:TL_START]


# --------------------------------------------------------------------- video

def test_exactly_one_video_carrying_the_explainer_id():
    assert SCAN.video_count == 1
    assert SCAN.video_attrs["id"] == VIDEO_ID


def test_video_keeps_the_native_shell_attributes():
    a = SCAN.video_attrs
    assert a["preload"] == "none" and "controls" in a and "playsinline" in a
    assert (a["width"], a["height"]) == ("1280", "720")
    assert a["poster"].endswith(SLUG + ".webp")


def test_source_names_the_manifest_mp4():
    assert SCAN.source_src == "../media/videos/" + ENTRY["mp4"]
    assert (MANIFEST.parent / ENTRY["mp4"]).is_file()
    mp4 = MANIFEST.parent / ENTRY["mp4"]
    assert mp4.stat().st_size == ENTRY["mp4_bytes"]


def test_fallback_line_still_names_the_asset_path():
    fallback = re.search(r"</video>", PAGE_HTML)
    assert fallback
    seg = PAGE_HTML[PAGE_HTML.index("<source"):fallback.start()]
    assert f"File: media/videos/{ENTRY['mp4']}" in seg


# ------------------------------------------------------------------ captions

def test_single_captions_track_matches_the_manifest_promises():
    assert len(SCAN.tracks) == 1
    tr = SCAN.tracks[0]
    assert tr["kind"] == ENTRY["captions_kind"] == "captions"
    assert tr["srclang"] == "en" and tr["label"] == "English" and "default" in tr
    assert tr["src"].endswith("/" + Path(ENTRY["captions"]).name)


def test_caption_file_exists_on_disk_and_ends_inside_the_duration():
    vtt = (MANIFEST.parent / ENTRY["captions"]).resolve()
    assert vtt.is_file()
    text = vtt.read_text(encoding="utf-8")
    assert text.startswith("WEBVTT")
    ends = [int(m[1]) * 60 + int(m[2]) + int(m[3]) / 1000
            for m in re.finditer(r"--> \d+:(\d+):(\d+)\.(\d+)", text)]
    assert ends and max(ends) <= ENTRY["duration_s"]


def test_captions_cue_titles_match_the_registry_labels():
    text = (MANIFEST.parent / ENTRY["captions"]).resolve().read_text(encoding="utf-8")
    for beat in BEATS:
        assert beat["label"] in text, beat["label"]


# --------------------------------------------------------------------- chips

def test_chip_count_matches_registry():
    assert len(SCAN.chips) == len(BEATS) == 4


def test_chip_group_is_a_labelled_real_group():
    assert len(SCAN.groups) == 1
    g = SCAN.groups[0]
    assert g["role"] == "group"
    assert g["aria-label"] == "Explainer chapter jump links"


def test_chips_parity_with_registry_beats():
    for chip, beat in zip(SCAN.chips, BEATS):
        a = chip["attrs"]
        assert float(a["data-seek"]) == pytest.approx(beat["t"])
        assert a["data-video"] == VIDEO_ID
        assert a["type"] == "button"
        m = re.match(r"(\d:\d{2})", chip["text"])
        assert m, chip["text"]
        badge, plain = m.group(1), chip["text"][m.end():].strip()
        assert badge == fmt(beat["t"]), (badge, beat["t"])
        label = beat["label"]
        assert plain == label.split("·", 1)[1].strip()
        assert a["aria-label"] == f"Jump to {fmt(beat['t'])} — {label}"
        assert re.search(rf'class="ve-chip-t">{re.escape(badge)}</span>', PAGE_HTML)


def test_chip_order_follows_the_timeline():
    seeks = [float(c["attrs"]["data-seek"]) for c in SCAN.chips]
    assert seeks == sorted(seeks)
    assert [b["t"] for b in BEATS] == sorted(b["t"] for b in BEATS)


def test_markup_order_video_then_chips_then_meta():
    iv = PAGE_HTML.index("<video ")
    ig = PAGE_HTML.index('<div class="ve-chapters"')
    im = PAGE_HTML.index('<div class="ve-meta">')
    it = PAGE_HTML.index(f'id="{TIMELINE_ID}"')
    assert iv < ig < im < it


def test_chapter_jumps_runtime_is_linked_after_ticks_before_pf4():
    scripts = re.findall(r'<script src="\.\./([a-z0-9.-]+\.js)"', PAGE_HTML)
    assert "chapter-jumps.js" in scripts
    assert scripts.index("video-chapters.js") < scripts.index("chapter-ticks.js") \
        < scripts.index("chapter-jumps.js") < scripts.index("pf4-verify.js")
    assert JUMPS.is_file()


def test_jumps_runtime_targets_this_video_id():
    js = JUMPS.read_text(encoding="utf-8")
    assert "data-video" in js and "currentTime" in js


# ---------------------------------------------------------------- ve-meta CTA

def test_two_ctas_point_at_real_anchor_ids():
    meta = re.search(r'<div class="ve-meta">(.*?)</div>', PAGE_HTML, re.S).group(1)
    hrefs = re.findall(r'href="#([^"]+)"', meta)
    assert hrefs == ["deep-dive", TIMELINE_ID]
    for h in hrefs:
        assert f'id="{h}"' in PAGE_HTML
    assert "ve-cta ve-cta-alt" in meta


# ------------------------------------------------------------------ timeline

def test_timeline_five_ordered_stages_one_open():
    steps = re.findall(
        r'<li class="fo-step"><details name="([^"]+)"( open)?>'
        r'<summary><span class="fo-dot" aria-hidden="true">(\d)</span>'
        r'<span class="fo-t">(.*?)</span><span class="fo-title">(.*?)</span>'
        r'<span class="fo-tag (fo-tag-\w+)">(.*?)</span></summary>', TL)
    assert len(steps) == 5
    assert {s[0] for s in steps} == {"fo-cs21"}           # one accordion group
    assert sum(1 for s in steps if s[1]) == 1             # exactly one open
    assert [int(s[2]) for s in steps] == [1, 2, 3, 4, 5]  # dot sequence
    for s in steps:
        assert s[3].strip() and s[4].strip() and s[6].strip()
    assert {s[5] for s in steps} == {"fo-tag-warn", "fo-tag-bad", "fo-tag-ok"}


def test_timeline_body_classes_exist_in_stylesheet():
    for cls in ("fo-timeline", "fo-tl-h", "fo-tl-sub", "fo-tl-list", "fo-step",
                "fo-dot", "fo-t", "fo-title", "fo-tag-ok", "fo-tag-warn",
                "fo-tag-bad", "fo-body", "fo-ev", "fo-src",
                "ve-chapters", "ve-chip", "ve-chip-t"):
        assert f".{cls}" in CSS_TEXT, cls


def test_timeline_has_source_line_and_chapter_mapping():
    src = re.search(r'<p class="fo-src">(.*?)</p>', TL, re.S).group(1)
    assert "README.md" in src and "2026-12-04" in src
    assert "chapters 01&ndash;04" in src


def test_stage_ids_unique():
    assert PAGE_HTML.count(f'id="{TIMELINE_ID}"') == 1
    assert PAGE_HTML.count('id="kv-rt-h"') == 1


# --------------------------------------------------------------- provenance

KEY_NUMBERS = [
    "3,072", "24,576", "24576", "196,608", "18.69", "31.86", "40.78",
    "$3.00", "$15.00", "$0.00", "MemoryMax=13G", "HTTP 200", "2 tok/s",
    "--kv-unified", "--parallel 8", "--ctx-size 24576", "0.00 GiB",
]


def test_every_key_timeline_number_preexists_in_the_page():
    for n in KEY_NUMBERS:
        assert n in PRE_TL, n


def test_timeline_numeric_tokens_are_all_grounding_checked():
    """Every multi-digit number printed in the timeline body occurs in the page
    before the timeline (table, prose or simulator)."""
    body = re.sub(r"<[^>]+>", " ", TL)
    toks = {t for t in re.findall(r"\d[\d,]*\.?\d*", body) if len(t.replace(",", "")) >= 2}
    pre_digits = set(re.findall(r"\d[\d,]*\.?\d*", PRE_TL))
    for t in toks:
        assert t in pre_digits, f"timeline number {t!r} appears nowhere before the timeline"


def test_cs21_readme_row_grounds_the_headline():
    row = [l for l in README.read_text(encoding="utf-8").splitlines()
           if l.startswith("| **CS 21**")]
    assert row and "196,608" in row[0] and "40.78" in row[0] and "18.69" in row[0]


# ----------------------------------------------------------------- JSON-LD

def test_two_ld_nodes_techarticle_then_videoobject():
    nodes = ld_nodes()
    assert [n["@type"] for n in nodes] == ["TechArticle", "VideoObject"]


def test_videoobject_fields_match_the_manifest():
    vo = ld_nodes()[1]
    assert vo["name"] == ENTRY["title"]
    assert vo["description"] == ENTRY["description"]
    assert vo["duration"] == f"PT{int(round(ENTRY['duration_s']))}S" == "PT30S"
    assert vo["contentUrl"] == ORIGIN + "/media/videos/" + ENTRY["mp4"]
    assert vo["thumbnailUrl"] == ORIGIN + "/media/videos/" + ENTRY["poster"]
    assert SCAN.video_attrs["poster"].endswith(ENTRY["poster"])
    assert (MANIFEST.parent / ENTRY["poster"]).is_file()


def test_videoobject_uploaddate_is_offset_iso_and_not_future():
    up = ld_nodes()[1]["uploadDate"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", up), up
    assert up[:10] <= "2026-12-29"                        # mp4 mtime is 2026-12-22


def test_videoobject_description_carries_no_markup():
    d = ld_nodes()[1]["description"]
    assert "<" not in d and "&amp;" not in d and "&lt;" not in d


def test_video_object_contract_cli_green_on_this_page():
    proc = subprocess.run(
        ["python3", str(ROOT / "scripts" / "video_object_contract_cli.py"),
         "--files", str(PAGE.relative_to(ROOT)), "--as-of", "2026-12-30"],
        capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 0, proc.stdout[-600:] + proc.stderr[-300:]


def test_explainer_parity_cli_has_no_finding_for_this_page():
    proc = subprocess.run(
        ["python3", str(ROOT / "scripts" / "check_video_explainer_parity.py")],
        capture_output=True, text=True, cwd=ROOT)
    rows = [l for l in proc.stdout.splitlines()
            if PAGE.name in l and "videoobject_missing" in l]
    assert rows == [], rows


# ----------------------------------------------------- reproduce + integrity

def test_reproduce_commands_name_real_scripts():
    repro = re.search(r'<section data-cs-section="reproduce".*?</section>', PAGE_HTML, re.S).group(0)
    for script in ("scripts/check_case_study_sections.py",
                   "scripts/generate_project_overview_videos.py"):
        assert script in repro
        assert (ROOT / script).is_file()


def test_tag_balance_survives_the_patch():
    class Balance(HTMLParser):
        VOID = {"meta", "link", "br", "img", "input", "source", "track",
                "path", "rect", "line", "circle", "use", "polygon", "polyline",
                "ellipse", "stop", "area", "base", "col", "embed", "hr", "wbr"}

        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack: list[str] = []
            self.mismatch = 0

        def handle_starttag(self, tag, attrs):
            if tag not in self.VOID:
                self.stack.append(tag)

        def handle_endtag(self, tag):
            if tag in self.VOID:
                return
            if self.stack and self.stack[-1] == tag:
                self.stack.pop()
            elif tag in self.stack:
                self.mismatch += 1
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()

    b = Balance()
    b.feed(PAGE_HTML)
    assert b.mismatch == 0 and b.stack == [], (b.mismatch, b.stack[:8])
