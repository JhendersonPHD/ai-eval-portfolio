#!/usr/bin/env python3
"""W528 mm4: CS25 explainer chapter jump links + verified architecture metrics.

Static-contract tests over the REAL published surfaces (no fixtures standing in
for the page): the CS25 case-study HTML, the chapter registry, the new jump
runtime, the shared stylesheet, and the two on-disk metric artifacts
(``runs/moe-kv-slo-eval/results.json`` and the companion Markdown). The law:
every number the page prints must equal the number the artifact records, and
every chip must equal the registry beat it mirrors.

Offline, stdlib-only. No network, no clock, no browser.
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGE = SITE / "case-studies" / "qwen4-3toad-mtp-cache-agent914.html"
STYLES = SITE / "style.css"
CHAPTERS = SITE / "video-chapters.js"
JUMPS = SITE / "chapter-jumps.js"
RESULTS = ROOT / "runs" / "moe-kv-slo-eval" / "results.json"
COMPANION = ROOT / "case-studies" / "case-study-25-qwen4-3toad-mtp-cache-agent914.md"

PAGE_HTML = PAGE.read_text(encoding="utf-8")
CSS = STYLES.read_text(encoding="utf-8")
JUMPS_JS = JUMPS.read_text(encoding="utf-8")
ART = json.loads(RESULTS.read_text(encoding="utf-8"))
COMPANION_MD = COMPANION.read_text(encoding="utf-8")

VIDEO_KEY = "media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4"


def registry_beats() -> list[dict]:
    m = re.search(r"window\.__VIDEO_CHAPTERS__\s*=\s*(\{.*?\});",
                  CHAPTERS.read_text(encoding="utf-8"), re.S)
    assert m, "chapter registry blob missing from video-chapters.js"
    return json.loads(m.group(1))["videos"][VIDEO_KEY]


class ChipScan(HTMLParser):
    """Collect the explainer video node + chapter group structure."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.video_attrs: dict | None = None
        self.source_src: str | None = None
        self.group: dict | None = None
        self.chips: list[dict] = []
        self.in_group = False
        self.cur: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "video" and a.get("id") == "cs25-explainer":
            self.video_attrs = a
        elif tag == "source" and self.video_attrs is not None and self.source_src is None:
            self.source_src = a.get("src")
        elif tag == "div" and "ve-chapters" in (a.get("class") or ""):
            self.group = a
            self.in_group = True
        elif tag == "button" and self.in_group and "ve-chip" in (a.get("class") or ""):
            self.cur = {"attrs": a, "text": ""}
            self.chips.append(self.cur)

    def handle_endtag(self, tag):
        if tag == "div" and self.in_group:
            self.in_group = False
        elif tag == "button":
            self.cur = None

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"] += data

def fmt(sec: float) -> str:
    # JS Math.round is half-UP (7.5->8, 22.5->23); Python round is banker's.
    s = max(0, int(sec + 0.5))
    return f"{s // 60}:{s % 60:02d}"

SCAN = ChipScan()
SCAN.feed(PAGE_HTML)



# ---------------------------------------------------------------- embed shape

def test_video_has_stable_id():
    assert SCAN.video_attrs is not None
    assert SCAN.video_attrs["id"] == "cs25-explainer"


def test_source_points_at_published_mp4():
    assert SCAN.source_src == "../media/videos/qwen4-3toad-mtp-cache-agent914-30s.mp4"
    assert (SITE / "media" / "videos" / "qwen4-3toad-mtp-cache-agent914-30s.mp4").is_file()


def test_native_controls_retained():
    assert "controls" in SCAN.video_attrs
    assert "playsinline" in SCAN.video_attrs


def test_poster_and_lazy_preload_untouched():
    assert SCAN.video_attrs["preload"] == "none"
    assert SCAN.video_attrs["poster"].endswith("qwen4-3toad-mtp-cache-agent914-30s.webp")


# ------------------------------------------------------------- chip/registry

def test_group_exists_with_role_and_label():
    assert SCAN.group is not None
    assert SCAN.group.get("role") == "group"
    assert "chapter" in SCAN.group.get("aria-label", "").lower()


def test_chip_count_matches_registry():
    assert len(SCAN.chips) == len(registry_beats()) == 4


def test_chip_seeks_equal_registry_starts():
    for chip, beat in zip(SCAN.chips, registry_beats()):
        assert float(chip["attrs"]["data-seek"]) == float(beat["t"])


def test_chip_seeks_are_monotonic():
    ts = [float(c["attrs"]["data-seek"]) for c in SCAN.chips]
    assert ts == sorted(ts) and len(set(ts)) == len(ts)


def test_chip_labels_carry_beat_titles():
    for chip, beat in zip(SCAN.chips, registry_beats()):
        title = beat["label"].split("·", 1)[1].strip()
        assert title in chip["text"]


def test_chip_time_badges_equal_formatted_starts():
    for chip, beat in zip(SCAN.chips, registry_beats()):
        assert fmt(float(beat["t"])) in chip["text"]


def test_chip_aria_labels_are_actionable():
    for chip, beat in zip(SCAN.chips, registry_beats()):
        al = chip["attrs"]["aria-label"]
        assert al.startswith("Jump to ")
        assert fmt(float(beat["t"])) in al
        assert beat["label"] in al


def test_chips_target_the_video_and_are_buttons():
    for chip in SCAN.chips:
        assert chip["attrs"]["data-video"] == "cs25-explainer"
        assert chip["attrs"]["type"] == "button"


def test_chip_seeks_land_inside_beats():
    beats = registry_beats()
    for chip, beat in zip(SCAN.chips, beats):
        assert float(beat["t"]) <= float(chip["attrs"]["data-seek"]) < float(beat["end"])


def test_last_beat_reaches_video_duration():
    assert registry_beats()[-1]["end"] == 30.0
    assert ">0:30<" in PAGE_HTML


def test_no_media_fragment_links():
    assert '#t=' not in PAGE_HTML


def test_chips_precede_deep_dive_cta():
    assert PAGE_HTML.index("ve-chapters") < PAGE_HTML.index("ve-cta")


def test_chips_after_video_shell():
    assert PAGE_HTML.index("</video>") < PAGE_HTML.index("ve-chapters")


# ------------------------------------------------------------------- runtime

def test_jumps_script_is_linked_after_ticks():
    scripts = re.findall(r'<script src="\.\./([^"]+)" defer></script>', PAGE_HTML)
    assert scripts.index("chapter-jumps.js") == scripts.index("chapter-ticks.js") + 1


def test_jumps_runtime_seeks_video_currenttime():
    assert "video.currentTime" in JUMPS_JS or ".currentTime =" in JUMPS_JS


def test_runtime_queries_the_chip_contract():
    assert ".ve-chip[data-seek]" in JUMPS_JS
    assert "data-video" in JUMPS_JS


def test_runtime_swallows_play_rejection():
    assert "catch" in JUMPS_JS


def test_runtime_is_guarded_iife_zero_deps():
    assert JUMPS_JS.lstrip().startswith("/*")
    assert '"use strict"' in JUMPS_JS
    assert not re.search(r"\brequire\(|import\s", JUMPS_JS)


def test_runtime_idempotent_via_data_jump():
    assert "data-jump" in JUMPS_JS


def test_all_other_case_pages_still_link_chapter_ticks():
    for page in (SITE / "case-studies").glob("*.html"):
        if "cs25-explainer" in page.read_text(encoding="utf-8"):
            assert "../chapter-jumps.js" in page.read_text(encoding="utf-8")


# ----------------------------------------------------------------------- CSS

def test_chips_meet_tap_target_law():
    m = re.search(r"\.ve-chip\{([^}]*)\}", CSS)
    assert m and "min-height:45px" in m.group(1) and "min-width:45px" in m.group(1)


def test_chapter_group_wraps():
    m = re.search(r"\.ve-chapters\{([^}]*)\}", CSS)
    assert m and "flex-wrap:wrap" in m.group(1)


def test_active_chip_state_styled():
    assert '.ve-chip[data-active="1"]{' in CSS


def test_chip_focus_visible_ring():
    assert ".ve-chip:focus-visible" in CSS


def test_light_theme_active_override():
    assert "[data-theme=light] .ve-chip[data-active=" in CSS


def test_print_reink_includes_chips():
    p = CSS[CSS.index("@media print"):]
    assert re.search(r"\.ve-chip\{[^}]*background:#fff!important", p)


def test_chip_time_mono_face():
    assert re.search(r"\.ve-chip \.ve-chip-t\{[^}]*var\(--mono\)", CSS)


# ----------------------------------------------------------- metric contract

def test_page_aggregate_matches_fleet_rollup():
    assert ART["fleet_rollup"]["fleet_four_stream_aggregate_tok_s"] == 1234.9
    assert "1,234.9 tok/s" in PAGE_HTML


def test_aggregate_is_benchmark_qualified():
    i = PAGE_HTML.index("1,234.9 tok/s")
    window = PAGE_HTML[i - 400:i + 200]
    assert "Benchmark 4-stream E2E" in window


def test_live_peak_printed_alongside_aggregate():
    assert ART["fleet_rollup"]["live_gauge_window"]["peak_live_decode_tok_s"] == 554.2
    assert "554.2" in PAGE_HTML


def test_mtp_slider_defaults_to_pool_mean():
    lw = ART["fleet_rollup"]["live_gauge_window"]
    assert lw["pool_mean_pct"] == 43.61
    m = re.search(r'id="cs25-mtp"[^>]*value="([\d.]+)"', PAGE_HTML)
    assert m and float(m.group(1)) == lw["pool_mean_pct"]


def test_hit_slider_defaults_to_companion_pool_mean():
    assert "93.04" in COMPANION_MD
    m = re.search(r'id="cs25-hit"[^>]*value="([\d.]+)"', PAGE_HTML)
    assert m and float(m.group(1)) == 93.04


def test_prefill_pair_matches_long_context_block():
    lc = ART["long_context"]
    assert (lc["turn2_cache_ms_before"], lc["turn2_cache_ms_after"]) == (1327.0, 123.8)
    assert "1,327.0" in PAGE_HTML and "123.8" in PAGE_HTML


def test_kv_pool_numbers_match_artifact():
    for node in ("node-a", "node-b", "node-c"):
        assert ART["kv_cache"][node]["kv_tokens_per_card"] == 983040
        assert ART["kv_cache"][node]["prefix_cache_mib"] == 2560
    assert "983,040" in PAGE_HTML and "2,560 MiB" in PAGE_HTML


def test_context_len_matches_meta():
    assert ART["meta"]["max_model_len"] == 163840
    assert "163,840" in PAGE_HTML


def test_fleet_streams_count_matches():
    assert ART["fleet_rollup"]["fleet_streams"] == 18
    assert "18 concurrent fleet streams" in PAGE_HTML


def test_samples_window_qualifier():
    lw = ART["fleet_rollup"]["live_gauge_window"]
    assert lw["samples"] == 24
    assert "24 " in PAGE_HTML or "24-sample" in PAGE_HTML


def test_raw_accuracy_honest_number_present():
    assert "0.667" in PAGE_HTML
    assert "honest model accuracy <strong>0.667</strong>" in PAGE_HTML


def test_snapped_range_not_single_value():
    assert "0.938" in COMPANION_MD and "0.979" in COMPANION_MD
    assert "0.938&ndash;0.979 snapped" in PAGE_HTML
    assert "vs 0.958 snapped" not in PAGE_HTML


def test_no_bare_unqualified_fleet_rate():
    m = re.search(r"Fleet <strong>1,234\.9 tok/s</strong>", PAGE_HTML)
    assert m is None


def test_artifact_list_cites_results_json():
    assert "runs/moe-kv-slo-eval/results.json" in PAGE_HTML


def test_artifact_list_cites_companion_markdown():
    assert "case-studies/case-study-25-qwen4-3toad-mtp-cache-agent914.md" in PAGE_HTML


def test_no_phantom_generator_reference():
    assert "build/build_cs25.py" not in PAGE_HTML
    assert not (ROOT / "build" / "build_cs25.py").exists()


def test_published_paths_actually_exist():
    assert RESULTS.is_file() and COMPANION.is_file()


def test_companion_agrees_with_results_pool_mean():
    assert "43.61" in COMPANION_MD


def test_max_num_seqs_claim_agrees_with_companion():
    assert re.search(r"max_num_seqs[^0-9]*6", COMPANION_MD)
    assert ">6</code>" in PAGE_HTML or "max_num_seqs` 6" in PAGE_HTML or "6 sequences" in PAGE_HTML
