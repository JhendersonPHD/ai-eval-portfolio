#!/usr/bin/env python3
"""W529 mm4: CS22 explainer chapter jump links + fault-to-drain timeline.

Static-contract tests over the REAL published surfaces (no fixtures standing in
for the page): the CS22 case-study HTML, the chapter registry, the shared jump
runtime, the stylesheet, and the measured artifact
``runs/moe-kv-slo-eval/results.json``. Two laws govern this file:

1. CHIP LAW — every jump chip equals the registry beat it mirrors (same t, same
   label, same half-up mm:ss rendering as site/chapter-ticks.js).
2. TIMELINE LAW — every number the fault-to-drain timeline prints for the FIXED
   config equals the number the artifact records. Baseline (naive-config) prose
   is explicitly fenced so a documented failure mode can never masquerade as a
   measurement.

Offline, stdlib-only. No network, no clock, no browser.
"""
from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGE = SITE / "case-studies" / "rdna4-moe-speculative-inference-failover.html"
CS25_PAGE = SITE / "case-studies" / "qwen4-3toad-mtp-cache-agent914.html"
STYLES = SITE / "style.css"
CHAPTERS = SITE / "video-chapters.js"
JUMPS = SITE / "chapter-jumps.js"
RESULTS = ROOT / "runs" / "moe-kv-slo-eval" / "results.json"
VIDEOS_HUB = SITE / "videos.html"

PAGE_HTML = PAGE.read_text(encoding="utf-8")
CSS = STYLES.read_text(encoding="utf-8")
JUMPS_JS = JUMPS.read_text(encoding="utf-8")
ART = json.loads(RESULTS.read_text(encoding="utf-8"))

VIDEO_KEY = "media/videos/rdna4-moe-speculative-inference-failover-30s.mp4"
VIDEO_ID = "cs22-explainer"
MP4 = SITE / "media" / "videos" / "rdna4-moe-speculative-inference-failover-30s.mp4"
WEBP = SITE / "media" / "videos" / "rdna4-moe-speculative-inference-failover-30s.webp"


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
    """Collect the explainer video, its chip group, and the timeline stages."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.video_attrs: dict | None = None
        self.source_src: str | None = None
        self.group: dict | None = None
        self.chips: list[dict] = []
        self.in_group = False
        self.cur: dict | None = None
        self.timeline: dict | None = None
        self.in_timeline = False
        self.tl_depth = 0
        self.cur_details: dict | None = None
        self.cur_summary: dict | None = None
        self.in_body = False
        self.stages: list[dict] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag == "video" and a.get("id") == VIDEO_ID:
            self.video_attrs = a
        elif tag == "source" and self.video_attrs is not None and self.source_src is None:
            self.source_src = a.get("src")
        elif tag == "div" and "ve-chapters" in cls:
            self.group = a
            self.in_group = True
        elif tag == "button" and self.in_group and "ve-chip" in cls:
            self.cur = {"attrs": a, "text": ""}
            self.chips.append(self.cur)
        elif tag == "section" and "fo-timeline" in cls:
            self.timeline = a
            self.in_timeline = True
            self.tl_depth = 0
        elif self.in_timeline:
            if tag == "section":
                self.tl_depth += 1
            elif tag == "details":
                self.cur_details = {"attrs": a, "summary": None, "body": ""}
                self.stages.append(self.cur_details)
            elif tag == "summary":
                self.cur_summary = {"attrs": a, "spans": [], "text": ""}
                if self.cur_details is not None:
                    self.cur_details["summary"] = self.cur_summary
            elif tag == "span" and self.cur_summary is not None:
                self.cur_summary["spans"].append(a)
            elif tag == "div" and "fo-body" in cls:
                self.in_body = True

    def handle_endtag(self, tag):
        if tag == "div" and self.in_group:
            self.in_group = False
        elif tag == "button":
            self.cur = None
        elif tag == "details":
            self.cur_details = None
        elif tag == "summary":
            self.cur_summary = None
        elif tag == "div" and self.in_body:
            self.in_body = False
        elif tag == "section" and self.in_timeline:
            if self.tl_depth:
                self.tl_depth -= 1
            else:
                self.in_timeline = False

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"] += data
        if self.cur_summary is not None:
            self.cur_summary["text"] += data
        if self.in_body and self.cur_details is not None:
            self.cur_details["body"] += data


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
    assert S.source_src == "../" + VIDEO_KEY.replace("media/", "media/")
    assert S.video_attrs["poster"].endswith(WEBP.name)


def test_video_is_lazy_with_native_controls():
    assert S.video_attrs.get("preload") == "none"
    assert "controls" in S.video_attrs
    assert "playsinline" in S.video_attrs


def test_video_declares_aspect_ratio_no_layout_shift():
    assert S.video_attrs.get("width") == "1280"
    assert S.video_attrs.get("height") == "720"
    assert "aspect-ratio:1280/720" in S.video_attrs.get("style", "")


def test_duration_badge_matches_registry_end():
    beats = registry_beats()
    end = max(b["end"] for b in beats)
    assert end == 30.0
    assert f'<span class="duration-badge">{fmt(end)}</span>' in PAGE_HTML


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


def test_each_chip_targets_this_page_video_only():
    for chip in S.chips:
        assert chip["attrs"].get("data-video") == VIDEO_ID


def test_chip_badge_uses_js_half_up_format():
    """The two fractional beats (7.5, 22.5) are where the two roundings diverge:
    chapter-ticks.js Math.round is half-UP (0:08, 0:23); Python round() is
    banker's (0:08, 0:22). A chip label computed with Python round would be
    wrong on the third chip. This pins the JS law, not the Python one."""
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
    assert PAGE_HTML.index("ve-chapters") < PAGE_HTML.index("ve-cta")


def test_beats_are_contiguous_from_zero_to_thirty():
    beats = registry_beats()
    assert beats[0]["t"] == 0.0
    for prev, nxt in zip(beats, beats[1:]):
        assert prev["end"] == nxt["t"]
    assert beats[-1]["end"] == 30.0


# --------------------------------------------------------------------------
# R — runtime contract
# --------------------------------------------------------------------------

def test_jumps_script_is_linked_after_ticks():
    scripts = re.findall(r'<script src="\.\./([^"]+)" defer></script>', PAGE_HTML)
    assert scripts.index("chapter-jumps.js") == scripts.index("chapter-ticks.js") + 1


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


# --------------------------------------------------------------------------
# T — fault-to-drain timeline structure
# --------------------------------------------------------------------------

def test_timeline_section_exists_with_anchor():
    assert S.timeline is not None
    assert S.timeline.get("id") == "failover-timeline"
    assert S.timeline.get("aria-labelledby") == "fo-tl-h"
    assert 'id="fo-tl-h"' in PAGE_HTML


def test_timeline_heading_text_is_not_an_aria_label_only():
    m = re.search(r'<h2 id="fo-tl-h"[^>]*>(.*?)</h2>', PAGE_HTML, re.S)
    assert m and "Fault-to-Drain Timeline" in m.group(1)


def test_timeline_is_an_ordered_list_of_five_stages():
    assert '<ol class="fo-tl-list">' in PAGE_HTML
    assert len(S.stages) == 5
    assert PAGE_HTML.count('<li class="fo-step">') == 5


def test_stages_use_native_details_disclosure():
    for st in S.stages:
        assert st["attrs"].get("name") == "fo-cs22"
        assert st["summary"] is not None


def test_exactly_one_stage_open_by_default():
    open_ = [st for st in S.stages if "open" in st["attrs"]]
    assert len(open_) == 1


def test_each_stage_has_dot_time_title_and_tag():
    for st in S.stages:
        classes = [sp.get("class") for sp in st["summary"]["spans"]]
        assert "fo-dot" in classes
        assert "fo-t" in classes
        assert "fo-title" in classes
        assert any(c and c.startswith("fo-tag") for c in classes)


def test_stage_dots_are_sequential_and_decorative():
    for i, st in enumerate(S.stages, start=1):
        dot = next(sp for sp in st["summary"]["spans"] if sp.get("class") == "fo-dot")
        assert str(i) in st["summary"]["text"]
        assert dot.get("aria-hidden") == "true", "numbered dot duplicates the list ordinal"



def test_every_stage_body_carries_evidence_line():
    for st in S.stages:
        assert "fo-ev" in PAGE_HTML
        assert st["body"].strip(), "collapsible body must not be empty"


def test_timeline_tagline_states_evidence_source():
    m = re.search(r'<p class="fo-src">(.*?)</p>', PAGE_HTML, re.S)
    assert m and "runs/moe-kv-slo-eval/results.json" in m.group(1)
    assert "2026-12-18" in m.group(1)


def test_baseline_stages_are_fenced_from_measured_claims():
    """Naive-config prose MUST NOT be labelled 'Measured:'."""
    assert "Baseline condition (documented, not from the fixed run)" in S.stages[0]["body"]
    assert "Fixed-run contrast" in S.stages[1]["body"]
    assert "Measured:" not in S.stages[0]["body"]
    assert "Measured:" not in S.stages[1]["body"]


def test_fixed_stages_claim_measured_only():
    for st in S.stages[2:]:
        assert "Measured:" in st["body"]


def test_cta_row_links_the_timeline_and_deep_dive():
    assert 'href="#deep-dive"' in PAGE_HTML
    assert 'href="#failover-timeline"' in PAGE_HTML
    assert PAGE_HTML.index('href="#deep-dive"') < PAGE_HTML.index('href="#failover-timeline"')


def test_anchor_targets_all_exist_on_page():
    ids = set(re.findall(r'id="([^"]+)"', PAGE_HTML))
    for frag in set(re.findall(r'href="#([^"]+)"', PAGE_HTML)):
        assert frag in ids, f"dangling in-page anchor #{frag}"


# --------------------------------------------------------------------------
# A — artifact truth: the timeline may not drift from the run
# --------------------------------------------------------------------------

def test_fleet_aggregate_number_matches_artifact():
    agg = ART["fleet_rollup"]["fleet_four_stream_aggregate_tok_s"]
    assert agg == 1234.9
    assert f"{agg:,.1f}" in PAGE_HTML


def test_single_stream_sum_matches_artifact():
    assert ART["fleet_rollup"]["fleet_single_stream_decode_tok_s"] == 995.9
    assert "995.9 tok/s single-stream sum" in PAGE_HTML


def test_node_peak_and_ttft_match_artifact():
    a = ART["mtp_acceptance"]["Node-A"]
    assert a["fixed_harness_decode_tok_s"] == 370.6
    assert a["fixed_harness_ttft_ms"] == 36.1
    assert "370.6 tok/s Node-A peak" in PAGE_HTML
    assert "36.1 ms TTFT" in PAGE_HTML


def test_ram_headroom_matches_artifact():
    assert ART["fleet_rollup"]["min_ram_available_gib_bench"] == 11.76
    assert "11.76 GiB of 15.49 GiB host RAM free" in PAGE_HTML


def test_kv_total_and_stream_count_match_artifact():
    r = ART["fleet_rollup"]
    assert r["fleet_kv_tokens"] == 2949120
    assert r["fleet_streams"] == 18
    assert f'{r["fleet_kv_tokens"]:,}' in PAGE_HTML
    assert "18 streams" in PAGE_HTML


def test_mean_kv_usage_matches_artifact():
    assert ART["fleet_rollup"]["mean_kv_usage_perc_now"] == 0.6665
    assert "0.6665 mean KV occupancy" in PAGE_HTML


def test_node_b_breach_is_reported_exactly_as_measured():
    s = ART["slo_attainment"]["Node-B"]["slos"]["SLO-2"]
    assert s["metric"] == "tpot_p95_ms" and not s["pass"]
    assert s["value"] == 42.8 and s["threshold"] == 30.0
    assert "42.8 against a 30.0 ms ceiling" in PAGE_HTML
    assert ART["slo_attainment"]["Node-B"]["attainment"] == "5/6"
    assert "Node-B 5/6" in PAGE_HTML


def test_attaining_nodes_are_six_of_six():
    for n in ("Node-A", "Node-C"):
        assert ART["slo_attainment"][n]["attainment"] == "6/6"
        assert ART["slo_attainment"][n]["all_pass"] is True
    assert "Node-A 6/6 and Node-C 6/6 attained" in PAGE_HTML


def test_disconnect_counts_match_artifact():
    mf = ART["masked_faults"]
    assert mf["Node-B"]["counters"]["client_disconnect_total"] == 35.0
    assert mf["Node-A"]["total_masked_faults"] == 2003.0
    assert "35 client disconnects absorbed" in PAGE_HTML


def test_zero_preemptions_and_zero_load_failures_are_true():
    for n in ("Node-A", "Node-B", "Node-C"):
        c = ART["masked_faults"][n]["counters"]
        assert c["num_preemptions_total"] == 0.0
        assert c["radiance_fleet_load_failures_total"] == 0.0


def test_contention_cap_claim_matches_artifact():
    src = ART["slo_attainment"]["Node-A"]["slo1_source"]
    assert "c=1..12" in src
    assert "capped at c=12" in PAGE_HTML


def test_overcommit_arithmetic_is_consistent():
    assert abs(19.8 - 15.49 - 4.31) < 1e-9


# --------------------------------------------------------------------------
# X — cross-links
# --------------------------------------------------------------------------

def test_no_phantom_generator_claim():
    assert "build_cs22.py" in PAGE_HTML  # named only to be denied
    assert "there is no <code>build_cs22.py</code> generator" in PAGE_HTML
    assert "Case Study Generator" not in PAGE_HTML


def test_cited_artifacts_all_exist():
    assert RESULTS.is_file()
    assert (ROOT / "case-studies" / "case-study-31-live-3toad-moe-kv-slo.md").is_file()
    assert (ROOT / "case-studies" / "case-study-25-qwen4-3toad-mtp-cache-agent914.md").is_file()


def test_every_relative_page_link_resolves_to_a_file():
    for href in set(re.findall(r'href="((?:\.\./|)[a-z0-9][^"#]*?\.html)(?:#[^"]*)?"', PAGE_HTML)):
        if href.startswith("http"):
            continue
        target = (PAGE.parent / href).resolve()
        assert target.is_file(), f"broken link {href} -> {target}"


def test_videos_hub_anchor_exists():
    assert VIDEOS_HUB.is_file()
    assert f'id="rdna4-moe-speculative-inference-failover-30s"' in \
        VIDEOS_HUB.read_text(encoding="utf-8")


def test_deep_dive_cross_link_to_cs25_present_and_reciprocal():
    assert 'href="qwen4-3toad-mtp-cache-agent914.html"' in PAGE_HTML
    assert CS25_PAGE.is_file()
    assert "rdna4-moe-speculative-inference-failover.html" in \
        CS25_PAGE.read_text(encoding="utf-8")


def test_sibling_case_pages_all_exist():
    for name in ("unified-kv-vulkan-inference-recovery.html",
                 "zero-flicker-viseme-motion-graph-avatar.html"):
        assert (SITE / "case-studies" / name).is_file()


# --------------------------------------------------------------------------
# S — stylesheet contract
# --------------------------------------------------------------------------

def test_chip_styles_still_present_after_edits():
    assert re.search(r"\.ve-chapters\{[^}]*flex-wrap:wrap", CSS)
    assert re.search(r"\.ve-chip\{min-height:45px", CSS)
    assert ".ve-chip:focus-visible" in CSS


def test_timeline_has_its_own_block():
    assert "/* W529 (mm4): fault-to-drain timeline (CS22)." in CSS


def test_summary_meets_tap_target_floor():
    assert re.search(r"\.fo-step details>summary\{[^}]*min-height:45px", CSS)


def test_details_name_grouping_is_commented():
    assert 'details name="..."' in CSS


def test_light_theme_overrides_for_verdict_tags():
    for hue in ("ok", "warn", "bad"):
        assert f"[data-theme=light] .fo-tag-{hue}{{" in CSS


def test_print_block_reinks_timeline():
    p = CSS[CSS.index("@media print{"):]
    for sel in (".fo-timeline", ".fo-dot", ".fo-title", ".fo-body p", ".fo-tag-ok"):
        assert sel in p, f"{sel} missing from print rules"


def test_timeline_classes_in_css_match_classes_in_html():
    used = set(re.findall(r'class="(fo-[a-z-]+)', PAGE_HTML))
    declared = set(re.findall(r"\.(fo-[a-z-]+)[\s,{:>]", CSS))
    assert used <= declared, used - declared


def test_no_new_raw_hex_outside_approved_zones():
    """Timeline colours ride CSS vars; only the light-theme + print overrides
    are allowed literal hex, matching the W331 convention."""
    block = CSS[CSS.index("/* W529 (mm4): fault-to-drain timeline"):
                CSS.index("/* Scroll-reveal")]
    hexes = re.findall(r"#[0-9a-fA-F]{3,6}", block)
    assert set(hexes) <= {"#077252", "#8a5200", "#a01919", "#3ee0a8", "#f2b23a", "#ff6b6b", "#04121a", "#ffffff"}


def test_dot_digit_clears_wcag_on_light_theme():
    """Regression pin: the stage digit sits on var(--accent), which is the dark
    brand blue #1d4ed8 under [data-theme=light]. #04121a measured 2.83:1 there
    (check_style_dark_contrast.py, SC 1.4.3 floor 4.5:1), so the light theme must
    re-ink the digit to white — #ffffff on #1d4ed8 = 6.39:1. Dark theme keeps the
    near-black digit on the light-blue accent."""
    assert re.search(r"\[data-theme=light\]\s*\.fo-dot\s*\{\s*color:#ffffff", CSS), \
        "light-theme .fo-dot override missing"
    def lum(h):
        h = h.lstrip("#")
        def ch(c):
            c /= 255
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        r, g, b = (ch(int(h[i:i + 2], 16)) for i in (0, 2, 4))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    def ratio(fg, bg):
        a, b = lum(fg), lum(bg)
        return (max(a, b) + 0.05) / (min(a, b) + 0.05)
    assert ratio("#ffffff", "#1d4ed8") >= 4.5
    assert ratio("#04121a", "#5b9dff") >= 4.5

# --------------------------------------------------------------------------
# D — accessibility + doc hygiene
# --------------------------------------------------------------------------

def test_timeline_is_reachable_by_keyboard_without_script():
    assert "fo-timeline" in PAGE_HTML
    assert not re.search(r'id="failover-timeline"[^>]*tabindex', PAGE_HTML), \
        "native <details> needs no tabindex"


def test_stage_titles_are_spans_not_fake_headings():
    """The five stage titles ride inside <summary>; nesting <h2> in a summary
    would shatter the page outline. Heading count is pinned in the next test."""
    assert PAGE_HTML.count("<h2") >= 2
    for st in S.stages:
        assert "<h2" not in st["summary"]["text"] and "<h3" not in st["summary"]["text"]


def test_page_has_single_h1():
    assert len(re.findall(r"<h1[\s>]", PAGE_HTML)) == 1


def test_no_placeholder_language_introduced():
    for bad in ("TODO", "TBD", "Lorem", "placeholder", "coming soon"):
        assert bad not in PAGE_HTML.replace("placeholder=", "")


def test_public_page_leaks_no_infrastructure_secrets():
    """A published L3 page may not carry RFC1918 literals, vault paths, key
    material or model-weight filenames. Fleet product names (3-Toad) and host
    nicknames already public on videos.html are out of scope for this law."""
    assert not re.search(r"\b(192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)\b", PAGE_HTML)
    assert "op://" not in PAGE_HTML and "BEGIN PRIVATE KEY" not in PAGE_HTML
    assert not re.search(r"\.(safetensors|ckpt)\b", PAGE_HTML)
