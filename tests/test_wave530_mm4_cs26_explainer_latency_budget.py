#!/usr/bin/env python3
"""W530 mm4: CS26 explainer chapter jump links + turn-latency budget table.

Static-contract tests over the REAL published surfaces (no fixture stands in for
the page): the CS26 case-study HTML, the chapter registry, the shared jump
runtime, the stylesheet, the case-study markdown artifacts, and the video hub.
Three laws govern this file:

1. CHIP LAW — every jump chip equals the registry beat it mirrors (same t, same
   label, same half-up mm:ss rendering as site/chapter-ticks.js).
2. BUDGET LAW — every number the latency-budget table prints is present, verbatim,
   in the markdown artifact its own Source column names. No row may cite one study
   and quote another's figure. The end-to-end row is ARITHMETIC, so it must be
   labelled derived and must recompute exactly from the rows above it.
3. PAGER LAW — next/prev navigation is one reciprocal pair: the hrefs resolve to
   real pages, and those pages link back to this one.

Offline, stdlib-only. No network, no clock, no browser.
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGE = SITE / "case-studies" / "realtime-multimodal-agent-chat-and-fleet-orchestration.html"
PREV_PAGE = SITE / "case-studies" / "qwen4-3toad-mtp-cache-agent914.html"
NEXT_PAGE = SITE / "case-studies" / "unified-kv-vulkan-inference-recovery.html"
CS24_PAGE = SITE / "case-studies" / "streaming-voice-vision-taint-a11y-verification.html"
STYLES = SITE / "style.css"
CHAPTERS = SITE / "video-chapters.js"
JUMPS = SITE / "chapter-jumps.js"
VIDEOS_HUB = SITE / "videos.html"

MD26 = ROOT / "case-studies" / "case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md"
MD24 = ROOT / "case-studies" / "case-study-24-fishstream-ttfa-wcag.md"

PAGE_HTML = PAGE.read_text(encoding="utf-8")
CSS = STYLES.read_text(encoding="utf-8")
JUMPS_JS = JUMPS.read_text(encoding="utf-8")
MD26_TXT = MD26.read_text(encoding="utf-8").replace("`", "")
MD24_TXT = MD24.read_text(encoding="utf-8").replace("`", "")

VIDEO_KEY = "media/videos/realtime-multimodal-agent-chat-and-fleet-orchestration-30s.mp4"
VIDEO_ID = "cs26-explainer"
SLUG = "realtime-multimodal-agent-chat-and-fleet-orchestration-30s"
MP4 = SITE / "media" / "videos" / (SLUG + ".mp4")
WEBP = SITE / "media" / "videos" / (SLUG + ".webp")


def registry_beats() -> list[dict]:
    m = re.search(r"window\.__VIDEO_CHAPTERS__\s*=\s*(\{.*?\});",
                  CHAPTERS.read_text(encoding="utf-8"), re.S)
    assert m, "chapter registry blob missing from video-chapters.js"
    return json.loads(m.group(1))["videos"][VIDEO_KEY]


def fmt(sec: float) -> str:
    """Mirror site/chapter-ticks.js: Math.round is half-UP, Python round is banker's."""
    s = int(sec + 0.5)
    return f"{s // 60}:{s % 60:02d}"


class Scan(HTMLParser):
    """Collect the explainer video, its chip group, the latency table, the pager."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.video_attrs: dict | None = None
        self.source_src: str | None = None
        self.group: dict | None = None
        self.in_group = False
        self.chips: list[dict] = []
        self.cur: dict | None = None
        self.lat: dict | None = None
        self.in_lat = False
        self.in_body = False
        self.rows: list[dict] = []
        self.cur_row: list[str] | None = None
        self.cell_buf: list[str] = []
        self.cell_tag: str | None = None
        self.budget_ctas: list[dict] = []
        self.pager: dict | None = None
        self.pager_links: list[dict] = []
        self.in_pager = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "video" and a.get("id") == VIDEO_ID:
            self.video_attrs = a
        elif tag == "source" and self.video_attrs is not None and self.source_src is None:
            self.source_src = a.get("src")
        elif "ve-chapters" in cls.split():
            self.group = a
            self.in_group = True
        elif self.in_group and "ve-chip" in cls.split():
            self.cur = {"attrs": a, "text": ""}
            self.chips.append(self.cur)
        elif "lat-block" in cls.split():
            self.lat = a
            self.in_lat = True
        elif tag == "tbody" and self.in_lat:
            self.in_body = True
        elif self.in_lat and self.in_body and tag == "tr":
            self.cur_row = []
            self.rows.append(self.cur_row)
        elif self.in_lat and self.in_body and tag in ("td", "th"):
            self.cell_tag = tag
            self.cell_buf = []
        elif tag == "a" and "ve-cta" in cls.split():
            self.budget_ctas.append(a)
        elif tag == "nav" and "cs-pager" in cls.split():
            self.pager = a
            self.in_pager = True
        elif self.in_pager and tag == "a":
            self.pager_links.append(a)

    def handle_endtag(self, tag):
        if tag == "div" and self.in_group:
            self.in_group = False
        elif tag == "button":
            self.cur = None
        elif tag in ("td", "th") and self.cell_tag is not None:
            self.cell_tag = None
            if self.cur_row is not None:
                self.cur_row.append(" ".join(" ".join(self.cell_buf).split()))
            self.cell_buf = []
        elif tag == "tr":
            self.cur_row = None
        elif tag == "tbody":
            self.in_body = False
        elif tag == "section" and self.in_lat:
            self.in_lat = False
        elif tag == "nav":
            self.in_pager = False

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"] += data
        if self.cell_tag is not None:
            self.cell_buf.append(data)

    @property
    def lat_rows(self) -> list[list[str]]:
        out = []
        for r in self.rows:
            cells = [" ".join(c.split()) for c in r]
            if cells:
                out.append(cells)
        return out


S = Scan()
S.feed(PAGE_HTML)


# --------------------------------------------------------------------------
# V — the 30s explainer embed itself
# --------------------------------------------------------------------------

def test_video_element_exists_with_stable_id():
    assert S.video_attrs is not None, f"<video id={VIDEO_ID}> missing"
    assert S.video_attrs["id"] == VIDEO_ID


def test_video_points_at_real_media_files_on_disk():
    assert MP4.is_file() and MP4.stat().st_size > 100_000
    assert WEBP.is_file() and WEBP.stat().st_size > 5_000


def test_video_source_and_poster_match_the_registry_key():
    assert S.source_src == "../" + VIDEO_KEY
    assert S.video_attrs["poster"] == "../" + VIDEO_KEY.replace(".mp4", ".webp")


def test_video_is_lazy_with_native_controls():
    assert S.video_attrs.get("preload") == "none"
    assert "controls" in S.video_attrs
    assert "playsinline" in S.video_attrs


def test_video_never_autoplays():
    """Autoplaying audio into a recruiter's face is the one sin a portfolio
    video cannot commit; the chip row is the opt-in instead."""
    assert "autoplay" not in S.video_attrs
    assert "muted" not in S.video_attrs


def test_video_declares_aspect_ratio_no_layout_shift():
    assert S.video_attrs.get("width") == "1280"
    assert S.video_attrs.get("height") == "720"
    assert "aspect-ratio:1280/720" in S.video_attrs.get("style", "")


def test_duration_badge_matches_registry_end():
    beats = registry_beats()
    end = max(b["end"] for b in beats)
    assert end == 30.0
    assert f'<span class="duration-badge">{fmt(end)}</span>' in PAGE_HTML


def test_video_fallback_names_the_asset_path():
    m = re.search(r"<source[^>]*>\s*(.*?)\s*</video>", PAGE_HTML, re.S)
    assert m and SLUG + ".mp4" in m.group(1)


# --------------------------------------------------------------------------
# C — chip / registry parity
# --------------------------------------------------------------------------

def test_chapter_group_is_present_and_labelled():
    assert S.group is not None
    assert S.group.get("role") == "group"
    assert S.group.get("aria-label") == "Explainer chapter jump links"


def test_chip_count_matches_registry():
    assert len(S.chips) == len(registry_beats()) == 4


def test_each_chip_seek_matches_registry_t():
    for chip, beat in zip(S.chips, registry_beats()):
        assert float(chip["attrs"]["data-seek"]) == beat["t"]

def test_chip_time_lives_in_its_own_mono_span():
    badges = re.findall(r'<span class="ve-chip-t">(\d+:\d\d)</span>', PAGE_HTML)
    assert badges == ["0:00", "0:08", "0:15", "0:23"]

def test_chip_badge_uses_js_half_up_format():
    """7.5 and 22.5 are where the two roundings diverge: chapter-ticks.js
    Math.round is half-UP (0:08, 0:23); Python round() is banker's (0:08, 0:22).
    This pins the JS law, not the Python one."""
    assert fmt(7.5) == "0:08" and fmt(22.5) == "0:23"
    assert fmt(0.0) == "0:00" and fmt(15.0) == "0:15"
    for chip, beat in zip(S.chips, registry_beats()):
        badge = re.search(r"(\d+:\d\d)", chip["text"])
        assert badge is not None, chip
        assert badge.group(1) == fmt(beat["t"])


def test_chip_text_is_label_without_number_prefix():
    for chip, beat in zip(S.chips, registry_beats()):
        stem = beat["label"].split("·", 1)[1].strip()
        assert stem in chip["text"]


def test_chip_aria_label_is_full_registry_label():
    for chip, beat in zip(S.chips, registry_beats()):
        assert chip["attrs"]["aria-label"] == \
            f"Jump to {fmt(beat['t'])} — {beat['label']}"


def test_chips_are_real_buttons():
    for chip in S.chips:
        assert chip["attrs"].get("type") == "button"


def test_chips_render_after_video_before_meta():
    assert PAGE_HTML.index("</video>") < PAGE_HTML.index("ve-chapters")
    assert PAGE_HTML.index("ve-chapters") < PAGE_HTML.index("ve-meta")


def test_beats_are_contiguous_from_zero_to_thirty():
    beats = registry_beats()
    assert beats[0]["t"] == 0.0
    for prev, nxt in zip(beats, beats[1:]):
        assert prev["end"] == nxt["t"]
    assert beats[-1]["end"] == 30.0


def test_cta_row_links_deep_dive_and_budget():
    hrefs = [c.get("href") for c in S.budget_ctas]
    assert hrefs == ["#deep-dive", "#latency-budget"], hrefs


def test_deep_dive_anchor_precedes_budget_anchor_in_source():
    assert PAGE_HTML.index('href="#deep-dive"') < PAGE_HTML.index('href="#latency-budget"')


# --------------------------------------------------------------------------
# R — runtime contract
# --------------------------------------------------------------------------

def test_jumps_script_is_linked_after_ticks():
    scripts = re.findall(r'<script src="\.\./([^"]+)" defer></script>', PAGE_HTML)
    assert scripts.index("chapter-jumps.js") == scripts.index("chapter-ticks.js") + 1


def test_jumps_script_loads_after_the_chapters_registry():
    scripts = re.findall(r'<script src="\.\./([^"]+)" defer></script>', PAGE_HTML)
    assert scripts.index("video-chapters.js") < scripts.index("chapter-jumps.js")


def test_jumps_runtime_file_exists():
    assert JUMPS.is_file()


def test_jumps_runtime_seeks_video_currenttime():
    assert "video.currentTime" in JUMPS_JS or ".currentTime =" in JUMPS_JS


def test_runtime_queries_the_chip_contract():
    assert ".ve-chip[data-seek]" in JUMPS_JS
    assert "data-video" in JUMPS_JS


def test_runtime_scopes_active_state_to_the_group():
    assert 'closest(".ve-chapters")' in JUMPS_JS


def test_runtime_swallows_play_rejection():
    assert "catch" in JUMPS_JS


def test_runtime_is_guarded_iife_zero_deps():
    assert JUMPS_JS.lstrip().startswith("/*")
    assert '"use strict"' in JUMPS_JS
    assert not re.search(r"\brequire\(|import\s", JUMPS_JS)


def test_runtime_idempotent_via_data_jump():
    assert "data-jump" in JUMPS_JS


def test_every_chip_video_id_resolves_on_this_page():
    for chip in S.chips:
        vid = chip["attrs"]["data-video"]
        assert f'id="{vid}"' in PAGE_HTML, f"chip targets orphan id {vid}"


def test_runtime_ignores_chips_without_a_seek_target():
    """data-seek is the whole selector contract: a chip without it is inert
    markup, not a broken control."""
    assert "data-seek]" in JUMPS_JS


# --------------------------------------------------------------------------
# L — the latency budget table: provenance law
# --------------------------------------------------------------------------

def test_budget_section_exists_with_anchor():
    assert S.lat is not None
    assert S.lat.get("id") == "latency-budget"
    assert S.lat.get("aria-labelledby") == "lat-heading"
    assert 'id="lat-heading"' in PAGE_HTML


def test_budget_heading_is_real_text_not_label_only():
    m = re.search(r'<h2 class="lat-h" id="lat-heading">(.*?)</h2>', PAGE_HTML, re.S)
    assert m and "Latency Budget" in m.group(1)


def test_budget_table_has_five_stage_rows():
    assert len(S.lat_rows) == 5, [r[0] for r in S.lat_rows]


def test_budget_rows_are_five_cells_each():
    for r in S.lat_rows:
        assert len(r) == 5, r


def test_budget_row_order_is_pipeline_order():
    stages = [r[0] for r in S.lat_rows]
    assert "Speech-to-text" in stages[0]
    assert "TTS" in stages[1]
    assert "first video chunk" in stages[2]
    assert "steady-state" in stages[3]
    assert "End-to-end" in stages[4]


def test_stt_row_values_all_exist_in_the_cs26_artifact():
    row = " ".join(S.lat_rows[0])
    for tok in ("2,667.1", "144.0", "156.9", "1.629", "11×–16.7×"):
        assert tok in row, f"{tok} missing from the rendered STT row"
        assert tok in MD26_TXT, f"{tok} is not in case-study-26 md"


def test_tts_row_values_all_exist_in_the_cs24_artifact():
    row = " ".join(S.lat_rows[1])
    for tok in ("2.1–17", "16.4", "275", "2,113", "37 reads"):
        assert tok in row, f"{tok} missing from the rendered TTS row"
    for tok in ("2.1–17", "16.4", "275 ms", "2,113", "37` reads".replace("`", "")):
        assert tok in MD24_TXT or tok.replace(" ms", "") in MD24_TXT, tok


def test_first_chunk_row_values_exist_in_the_cs26_artifact():
    row = " ".join(S.lat_rows[2])
    for tok in ("672.7", "5.023", "6.477"):
        assert tok in row and tok in MD26_TXT, tok


def test_steady_chunk_row_values_exist_in_the_cs26_artifact():
    row = " ".join(S.lat_rows[3])
    for tok in ("647.7", "37.05", "0%"):
        assert tok in row, f"{tok} missing from the rendered steady row"
        assert tok in MD26_TXT, f"{tok} is not in case-study-26 md"


def test_every_measured_row_names_the_study_it_cites():
    assert "case-study-26" in S.lat_rows[0][4]
    assert "case-study-24-fishstream" in S.lat_rows[1][4]
    assert "case-study-26" in S.lat_rows[2][4]
    assert "case-study-26" in S.lat_rows[3][4]


def test_tts_figure_is_not_attributed_to_cs26():
    """275 ms TTFA is the CS 24 streaming-voice measurement. Attributing it to
    the CS 26 study would be a fabricated source."""
    assert "case-study-24-fishstream-ttfa-wcag.md" in S.lat_rows[1][4]
    assert "case-study-26" not in S.lat_rows[1][4]


def test_derived_row_is_labelled_as_arithmetic():
    row = " ".join(S.lat_rows[4])
    assert "derived sum, not a direct measurement" in row


def test_derived_row_arithmetic_recomputes_exactly():
    assert abs((144.0 + 275 + 672.7) - 1091.7) < 1e-9
    assert "144.0 + 275 + 672.7 = 1,091.7 ms" in " ".join(S.lat_rows[4])


def test_derived_sum_is_not_presented_as_an_artifact_measurement():
    """1,091.7 is computed here; it must not appear in either markdown artifact
    as if it had been measured."""
    assert "1,091.7" not in MD26_TXT
    assert "1,091.7" not in MD24_TXT
    assert "Arithmetic on the rows above" in S.lat_rows[4][4]


def test_budget_caption_declares_the_hardware():
    m = re.search(r'<caption class="lat-cap">(.*?)</caption>', PAGE_HTML, re.S)
    assert m
    cap = " ".join(m.group(1).split())
    assert "GPU-Node-T" in cap and "GPU-Node-D" in cap
    assert "first avatar frame out" in cap


def test_budget_states_it_excludes_llm_ttft_and_rtt():
    m = re.search(r'<p class="lat-sub">(.*?)</p>', PAGE_HTML, re.S)
    assert m
    sub = " ".join(m.group(1).split())
    assert "excludes upstream LLM TTFT and network RTT" in sub


def test_exclusion_matches_the_artifact_limitation():
    assert "upstream LLM time-to-first-token" in MD26_TXT


def test_budget_note_scopes_the_single_sample_caveat():
    m = re.search(r'<p class="lat-note">(.*?)</p>', PAGE_HTML, re.S)
    assert m
    note = " ".join(m.group(1).split())
    assert "single-sample medians" in note
    assert "5.01 s" in note


def test_budget_table_is_inside_a_scroll_wrap():
    # W832 hardened the wrapper with role=region + aria-label between this
    # test's writing and HEAD; the law is the .tw+tabindex wrapper itself.
    assert re.search(r'<div class="tw" tabindex="0" role="region"[^>]*>'
                     r'\s*<table class="lat-table">', PAGE_HTML), \
        "wide table needs the .tw overflow wrapper like every other table here"


def test_budget_section_precedes_the_simulator():
    assert PAGE_HTML.index('id="latency-budget"') < PAGE_HTML.index('class="cs26-sim"')


def test_budget_defaults_agree_with_the_simulator_inputs():
    """The simulator's slider defaults ARE the table's measured values; a drift
    between the two is a silent contradiction on the same page."""
    for vid, want in (("cs26-stt", 157), ("cs26-tts", 275), ("cs26-dit", 673)):
        m = re.search(rf'id="{vid}"[^>]*value="(\d+)"', PAGE_HTML)
        assert m, vid
        assert int(m.group(1)) == want
    assert "144.0 ms CUDA STT" in PAGE_HTML and "275 ms streaming TTS TTFA" in PAGE_HTML \
        and "672.7 ms first DiT video chunk" in PAGE_HTML


def test_no_lat_value_invents_a_number():
    """Every decimal token in the table body must be traceable to an artifact or
    be the explicitly derived sum."""
    body = re.search(r'<tbody>(.*?)</tbody>',
                     PAGE_HTML[PAGE_HTML.index('id="latency-budget"'):], re.S).group(1)
    allowed = {"1,091.7"}
    for tok in set(re.findall(r"\d[\d,]*\.\d", body)):
        assert tok in MD26_TXT or tok in MD24_TXT or tok in allowed, tok


# --------------------------------------------------------------------------
# N — pager laws
# --------------------------------------------------------------------------

def test_exactly_one_pager_on_the_page():
    assert PAGE_HTML.count('class="cs-pager"') == 1


def test_pager_is_a_nav_landmark_with_a_label():
    assert S.pager is not None
    assert S.pager.get("aria-label") == "Case study pagination"


def test_pager_has_one_prev_and_one_next():
    kinds = sorted(a.get("class") for a in S.pager_links)
    assert kinds == ["cs-pager-next", "cs-pager-prev"]


def test_prev_points_at_cs25_with_rel_prev():
    prev = next(a for a in S.pager_links if a.get("class") == "cs-pager-prev")
    assert prev.get("rel") == "prev"
    assert prev["href"] == "qwen4-3toad-mtp-cache-agent914.html"
    assert PREV_PAGE.is_file()


def test_next_points_at_cs21_with_rel_next():
    nxt = next(a for a in S.pager_links if a.get("class") == "cs-pager-next")
    assert nxt.get("rel") == "next"
    assert nxt["href"] == "unified-kv-vulkan-inference-recovery.html"
    assert NEXT_PAGE.is_file()


def test_pager_labels_state_direction():
    text = re.search(r'<nav class="cs-pager".*?</nav>', PAGE_HTML, re.S).group(0)
    assert "Previous" in text and "Next" in text


def test_pager_titles_name_the_case_studies():
    text = re.search(r'<nav class="cs-pager".*?</nav>', PAGE_HTML, re.S).group(0)
    assert "CS 25" in text and "CS 21" in text


def test_prev_page_links_back_here():
    html = PREV_PAGE.read_text(encoding="utf-8")
    assert "realtime-multimodal-agent-chat-and-fleet-orchestration.html" in html


def test_next_page_links_back_here():
    html = NEXT_PAGE.read_text(encoding="utf-8")
    assert "realtime-multimodal-agent-chat-and-fleet-orchestration.html" in html


def test_pager_reciprocity_is_via_rel_not_prose():
    assert 'rel="prev"' in PREV_PAGE.read_text(encoding="utf-8") or \
        'rel="next"' in NEXT_PAGE.read_text(encoding="utf-8")


def test_pager_is_last_content_before_main_closes():
    assert PAGE_HTML.index('class="cs-pager"') > PAGE_HTML.index('id="verify-60s"')


# --------------------------------------------------------------------------
# A — accessibility
# --------------------------------------------------------------------------

def test_budget_table_has_a_caption():
    assert re.search(r'<table class="lat-table">\s*<caption', PAGE_HTML)


def test_budget_table_column_headers_are_scoped():
    head = re.search(r"<thead>.*?</thead>",
                     PAGE_HTML[PAGE_HTML.index('id="latency-budget"'):], re.S).group(0)
    assert head.count('<th scope="col">') == 5


def test_budget_table_row_headers_are_scoped():
    body = re.search(r"<tbody>.*?</tbody>",
                     PAGE_HTML[PAGE_HTML.index('id="latency-budget"'):], re.S).group(0)
    assert body.count('<th scope="row">') == 5


def test_stage_names_are_row_headers_not_cells():
    """A screen reader must announce the stage when reading any cell in the
    row; that only happens if the stage opens the row as a scoped th."""
    body = re.search(r"<tbody>.*?</tbody>",
                     PAGE_HTML[PAGE_HTML.index('id="latency-budget"'):], re.S).group(0)
    assert len(re.findall(r'<tr[^>]*>\s*<th scope="row">', body)) == 5



def test_chips_meet_the_wcag_22_min_target_floor():
    assert re.search(r"\.ve-chip\{min-height:45px;min-width:45px", CSS)


def test_derived_row_is_not_marked_by_colour_alone():
    """SC 1.4.1: the tinted background must ride with a text declaration."""
    assert "derived sum, not a direct measurement" in " ".join(S.lat_rows[4])


def test_budget_section_uses_labelledby_not_aria_label_only():
    assert 'aria-labelledby="lat-heading"' in PAGE_HTML
    assert "aria-label=\"Latency Budget" not in PAGE_HTML


# --------------------------------------------------------------------------
# S — stylesheet contract
# --------------------------------------------------------------------------

def test_lat_block_has_its_own_commented_css_section():
    assert "/* W530 (mm4) CS 26 turn-latency budget table." in CSS


def test_lat_screen_block_carries_zero_raw_hex():
    """The on-screen block rides tokens only; no new literal colour."""
    block = CSS[CSS.index("/* W530 (mm4) CS 26 turn-latency budget table"):
                CSS.index("/* Scroll-reveal")]
    assert re.findall(r"#[0-9a-fA-F]{3,6}", block) == []


def test_lat_classes_all_declared():
    used = set(re.findall(r'class="(lat-[a-z-]+)', PAGE_HTML))
    declared = set(re.findall(r"\.(lat-[a-z-]+)[\s,{:>]", CSS))
    assert used <= declared, used - declared


def test_lat_table_is_full_width_and_collapsed():
    assert re.search(r"\.lat-table\{width:100%;border-collapse:collapse", CSS)


def test_lat_caption_is_top_left_aligned():
    assert re.search(r"\.lat-table caption,\.lat-cap\{caption-side:top;text-align:left", CSS)


def test_derived_row_carries_a_structural_marker():
    assert re.search(r"\.lat-derived th\{border-left:3px solid var\(--accent\)", CSS)


def test_light_theme_needs_no_lat_override():
    """Every lat colour is a var(), so the light token set carries it. Pinning
    this stops a future wave from duplicating hex overrides here."""
    block = CSS[CSS.index("/* W530 (mm4) CS 26 turn-latency budget table"):
                CSS.index("/* Scroll-reveal")]
    assert "[data-theme=light]" not in block


def test_chip_styles_still_present_after_edits():
    assert re.search(r"\.ve-chapters\{[^}]*flex-wrap:wrap", CSS)
    assert ".ve-chip:focus-visible" in CSS


# --------------------------------------------------------------------------
# X — print contract
# --------------------------------------------------------------------------

def test_print_block_reinks_the_budget_table():
    p = CSS[CSS.index("@media print{"):]
    for sel in (".lat-table caption", ".lat-table thead th", ".lat-table th",
                ".lat-derived th", ".lat-derived td", ".lat-note"):
        assert sel in p, f"{sel} missing from print rules"


def test_print_rules_live_inside_the_w334_block():
    """There are ten @media print blocks; the .lat rules must sit in the one
    that already carries the --print-ink tokens, not in a detached orphan."""
    i = CSS.index(".lat-table caption,.lat-sub,.lat-note")
    start = CSS.rindex("@media print{", 0, i)
    end = CSS.index("}", i)
    assert ".fo-tag-ok" in CSS[start:i], "drifted out of the recruiter-PDF block"


def test_print_derived_row_keeps_a_visible_edge():
    assert re.search(r"\.lat-derived th\{border-left-color:var\(--print-ink\)!important\}", CSS)


def test_cs_pager_is_hidden_on_paper():
    assert re.search(r"@media print\{\.cs-pager\{display:none\}\}", CSS)


# --------------------------------------------------------------------------
# C — cross-links
# --------------------------------------------------------------------------

def test_related_row_lists_sibling_studies_and_the_hub():
    li = re.search(r"<strong>Related Case Studies:</strong>(.*?)</li>", PAGE_HTML, re.S).group(1)
    for href in ("qwen4-3toad-mtp-cache-agent914.html",
                 "unified-kv-vulkan-inference-recovery.html",
                 "streaming-voice-vision-taint-a11y-verification.html",
                 f"../videos.html#{SLUG}"):
        assert href in li, href


def test_related_pages_all_exist():
    for p in (PREV_PAGE, NEXT_PAGE, CS24_PAGE):
        assert p.is_file(), p


def test_videos_hub_anchor_exists():
    assert VIDEOS_HUB.is_file()
    assert f'id="{SLUG}"' in VIDEOS_HUB.read_text(encoding="utf-8")


def test_tts_source_cited_by_name_in_the_related_row():
    li = re.search(r"<strong>Related Case Studies:</strong>(.*?)</li>", PAGE_HTML, re.S).group(1)
    assert "275 ms" in li

def test_every_relative_page_link_resolves_to_a_file():
    for href in set(re.findall(r'href="((?:\.\./|)[a-z0-9][^"#?]*?\.html)(?:[?#][^"]*)?"', PAGE_HTML)):
        if href.startswith(("http://", "https://", "//")):
            continue
        target = (PAGE.parent / href).resolve()
        assert target.is_file(), f"broken link {href} -> {target}"


# --------------------------------------------------------------------------
# D — structure + doc hygiene
# --------------------------------------------------------------------------

def test_all_element_ids_are_unique():
    ids = re.findall(r'id="([^"]+)"', PAGE_HTML)
    dupes = {i for i in ids if ids.count(i) > 1}
    assert not dupes, dupes


def test_in_page_anchors_all_resolve():
    ids = set(re.findall(r'id="([^"]+)"', PAGE_HTML))
    for frag in set(re.findall(r'href="#([^"]+)"', PAGE_HTML)):
        assert frag in ids, f"dangling in-page anchor #{frag}"


def test_page_has_single_h1():
    assert len(re.findall(r"<h1[\s>]", PAGE_HTML)) == 1


def test_budget_heading_does_not_break_the_outline():
    """The table sits mid-article: an h1 there would shatter the document
    outline and the recruiter PDF bookmarks."""
    assert '<h1 class="lat-h"' not in PAGE_HTML


def test_no_placeholder_language_introduced():
    for bad in ("TODO", "TBD", "Lorem", "coming soon"):
        assert bad not in PAGE_HTML


def test_public_page_leaks_no_infrastructure_secrets():
    assert not re.search(r"\b(192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)\b", PAGE_HTML)
    assert "op://" not in PAGE_HTML and "BEGIN PRIVATE KEY" not in PAGE_HTML
    assert not re.search(r"\.(safetensors|ckpt)\b", PAGE_HTML)


def test_no_unreleased_model_weight_or_key_path_in_the_table():
    body = PAGE_HTML[PAGE_HTML.index('id="latency-budget"'):PAGE_HTML.index('class="cs26-sim"')]
    assert "sk-" not in body and "Bearer " not in body
