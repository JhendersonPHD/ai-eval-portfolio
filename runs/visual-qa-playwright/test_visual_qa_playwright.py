"""Visual & contrast QA harness pins (wave-51 origin; W397 adds the
README measured-summary law).

Drives the REAL ``tools/visual_qa_playwright.py`` against tiny fixture
sites in ``tmp_path`` (never the live site, except for the live census
anchor) and pins the two laws that a naive audit gets wrong:

* an off-screen ``loading="lazy"`` image is NOT a broken-media defect —
  the harness forces it eager and re-measures ``naturalWidth``;
* a dark-text-on-gradient button is NOT a low-contrast defect — the
  harness resolves gradient stops and takes the worst stop.

Plus true-positive pins: page overflow, an element with no scrollable
ancestor, real low contrast, a genuinely broken image, console errors,
CLI exit codes and determinism.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent.parent.parent
TOOL = REPO / "tools" / "visual_qa_playwright.py"

sys.path.insert(0, str(REPO / "tools"))
import visual_qa_playwright as vqa  # noqa: E402

TINY_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20">'
    '<rect width="40" height="20" fill="#336699"/></svg>\n'
)


def build_site(root: Path, index_body: str, extra: dict[str, str] | None = None) -> Path:
    (root / "media").mkdir(parents=True, exist_ok=True)
    (root / "media" / "ok.svg").write_text(TINY_SVG)
    for rel, body in (extra or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    (root / "index.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<style>body{margin:0;background:#ffffff;color:#111111}</style>"
        f"</head><body>{index_body}</body></html>\n"
    )
    return root


def run(site: Path) -> dict:
    return vqa.audit(site)


def rec(report: dict, vp: str = "desktop", page: str = "index.html") -> dict:
    return report["results"][f"{vp}:{page}"]


# --- law 1: lazy off-screen media is not a defect -----------------------

def test_lazy_offscreen_image_is_not_broken_media(tmp_path):
    body = (
        '<div style="height:6000px">spacer</div>'
        '<img src="media/ok.svg" loading="lazy" width="40" height="20">'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["media"] == [], r["media"]
    assert r["request_failures"] == []


def test_genuinely_broken_image_is_reported(tmp_path):
    body = '<img src="media/missing.svg" width="40" height="20">'
    r = rec(run(build_site(tmp_path / "s", body)))
    assert [m["src"] for m in r["media"]] == ["media/missing.svg"]


def test_lazy_broken_image_is_still_reported(tmp_path):
    """Forcing eager must not launder a real 404 into a pass."""
    body = (
        '<div style="height:6000px">spacer</div>'
        '<img src="media/missing.svg" loading="lazy" width="40" height="20">'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert [m["src"] for m in r["media"]] == ["media/missing.svg"]


# --- law 2: gradient backgrounds resolve --------------------------------

def test_dark_text_on_gradient_button_passes(tmp_path):
    body = (
        '<button style="background-image:linear-gradient(rgb(75,240,180),'
        'rgb(34,199,140));color:rgb(3,32,24);font-size:13px">Read CS 21</button>'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["contrast"] == [], r["contrast"]


def test_low_contrast_on_gradient_worst_stop_is_reported(tmp_path):
    """Worst stop wins: light text over a near-white gradient stop fails."""
    body = (
        '<button style="background-image:linear-gradient(rgb(20,20,20),'
        'rgb(250,250,250));color:rgb(240,240,240);font-size:13px">Pale label</button>'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["contrast"], "expected a contrast defect at the light stop"
    assert all(c["ratio"] < c["need"] for c in r["contrast"])


def test_mid_blend_failure_is_caught_when_both_stops_pass(tmp_path):
    """Black text on red->green passes at both stops and fails mid-blend.

    Browsers blend the STORED sRGB channels; luminance curves against
    those stored values, so the blend can be darker than either stop.
    Stop-only sampling reports a pass here and is wrong.
    """
    body = (
        '<div style="background-image:linear-gradient(90deg,rgb(255,0,0),'
        'rgb(0,200,0));color:rgb(0,0,0);font-size:13px">Black on red to green</div>'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["contrast"], "expected a mid-blend contrast defect"
    worst = min(c["ratio"] for c in r["contrast"])
    assert worst < 4.5


def test_translucent_gradient_stop_is_composited_over_the_backdrop(tmp_path):
    """A translucent stop must be composited, not dropped."""
    body = (
        '<div style="background:#ffffff">'
        '<div style="background-image:linear-gradient(rgba(0,0,0,0.05),'
        'rgba(0,0,0,0.05));color:#bbbbbb;font-size:14px">'
        'Faint text on a faint scrim</div></div>'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["contrast"], "expected the composited scrim to still fail"


def test_text_over_background_image_is_unresolved_not_a_defect(tmp_path):
    """Pixels under text on a photo cannot be derived from CSS."""
    body = (
        '<div style="background-image:url(media/ok.svg);background-size:cover">'
        '<p style="color:#888888;font-size:14px">Copy over a picture</p></div>'
    )
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["contrast"] == []
    assert r["unresolved_contrast"], "expected an unresolved entry"
    assert r["unresolved_contrast"][0]["why"] == "text over a background image"


def test_unresolved_contrast_does_not_gate_clean(tmp_path):
    body = (
        '<div style="background-image:url(media/ok.svg)">'
        '<p style="color:#888888;font-size:14px">Copy over a picture</p></div>'
    )
    s = vqa.summarize(run(build_site(tmp_path / "s", body)))
    assert s["totals"]["unresolved_contrast"] >= 1
    assert s["clean"] is True


def test_plain_low_contrast_text_is_reported(tmp_path):
    body = '<p style="color:#bbbbbb;font-size:14px">Faint body copy here</p>'
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["contrast"], "expected a contrast defect"
    assert r["contrast"][0]["need"] == 4.5


def test_large_bold_text_uses_the_3_to_1_threshold(tmp_path):
    """Ratio 3.4 passes for large bold text and fails for body text."""
    fg = "rgb(120,120,120)"
    large = (f'<h1 style="color:{fg};font-size:32px;font-weight:700">'
             'Large heading text</h1>')
    body = f'<p style="color:{fg};font-size:14px">Small body text</p>'
    assert rec(run(build_site(tmp_path / "large", large)))["contrast"] == []
    got = rec(run(build_site(tmp_path / "small", body)))["contrast"]
    assert got and got[0]["need"] == 4.5


# --- law 3: overflow containment ---------------------------------------

def test_page_overflow_is_reported(tmp_path):
    body = '<div style="width:3000px;height:10px">wide</div>'
    r = rec(run(build_site(tmp_path / "s", body)))
    assert r["page_overflow"] is True
    assert r["document_width"] > r["viewport_width"]


def test_wide_table_in_scroll_container_is_information_not_defect(tmp_path):
    body = (
        '<div style="overflow-x:auto;width:300px">'
        '<table style="width:1200px"><tr><td>cell</td></tr></table></div>'
    )
    r = rec(run(build_site(tmp_path / "s", body)), "mobile")
    assert r["page_overflow"] is False
    assert r["uncontained"] == []
    assert r["scrollable"], "expected the table to be listed as scrollable info"


def test_svg_child_inside_scrollable_figure_is_not_uncontained(tmp_path):
    """The <svg> root clips its own descendants; that is not a defect."""
    body = (
        '<figure style="overflow-x:auto;width:300px">'
        '<svg viewBox="0 0 900 100" width="900" height="100">'
        '<rect x="800" y="0" width="100" height="100" fill="#333"/></svg></figure>'
    )
    r = rec(run(build_site(tmp_path / "s", body), ), "mobile")
    assert r["uncontained"] == [], r["uncontained"]
    assert r["page_overflow"] is False


def test_uncontained_element_is_reported(tmp_path):
    body = '<div style="position:absolute;left:360px;width:400px;height:10px">x</div>'
    r = rec(run(build_site(tmp_path / "s", body), ), "mobile")
    assert r["page_overflow"] is False or r["uncontained"]
    assert r["uncontained"], "expected an uncontained element"
    assert r["uncontained"][0]["ctx"] == "none"


# --- console / request failures ----------------------------------------

def test_console_error_is_captured(tmp_path):
    body = "<script>console.error('boom from fixture')</script>"
    r = rec(run(build_site(tmp_path / "s", body)))
    assert any("boom from fixture" in e for e in r["console_errors"])


def test_pageerror_is_captured(tmp_path):
    body = "<script>throw new Error('uncaught fixture error')</script>"
    r = rec(run(build_site(tmp_path / "s", body)))
    assert any("uncaught fixture error" in e for e in r["console_errors"])


# --- page census --------------------------------------------------------

def test_case_studies_are_included_in_the_page_list(tmp_path):
    site = build_site(tmp_path / "s", "<p>hello there</p>", extra={
        "case-studies/a.html": "<p>alpha study body</p>",
        "case-studies/b.html": "<p>beta study body</p>",
    })
    assert vqa.page_list(site) == ["index.html", "case-studies/a.html",
                                   "case-studies/b.html"]
    report = run(site)
    assert len(report["results"]) == 2 * 3


# --- summarisation / chart / CLI ---------------------------------------

def test_summary_totals_and_clean_flag(tmp_path):
    body = '<p style="color:#bbbbbb;font-size:14px">Faint body copy here</p>'
    s = vqa.summarize(run(build_site(tmp_path / "s", body)))
    assert s["clean"] is False
    assert s["totals"]["contrast"] >= 1


def test_chart_svg_is_deterministic_and_escaped(tmp_path):
    body = "<p>clean body copy</p>"
    rep = run(build_site(tmp_path / "s", body))
    s = vqa.summarize(rep)
    a, b = vqa.chart_svg(s), vqa.chart_svg(vqa.summarize(rep))
    assert a == b
    assert a.startswith("<svg") and a.rstrip().endswith("</svg>")
    assert "defects=0" in a


def test_cli_exit_codes_and_artifacts(tmp_path):
    site = build_site(tmp_path / "s", "<p>clean body copy</p>")
    clean_out = tmp_path / "clean"
    rc = subprocess.run(
        [sys.executable, str(TOOL), "--site", str(site), "--out", str(clean_out)],
        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr
    assert "clean=True" in rc.stdout
    assert (clean_out / "results.json").is_file()
    assert (clean_out / "visual_qa_matrix.svg").is_file()

    bad = build_site(tmp_path / "bad", '<p style="color:#bbbbbb">Faint copy</p>')
    rc = subprocess.run(
        [sys.executable, str(TOOL), "--site", str(bad)],
        capture_output=True, text=True)
    assert rc.returncode == 1
    assert "clean=False" in rc.stdout


def test_cli_check_reproduces_committed_results(tmp_path):
    site = build_site(tmp_path / "s", "<p>clean body copy</p>")
    out = tmp_path / "out"
    subprocess.run([sys.executable, str(TOOL), "--site", str(site),
                    "--out", str(out)], capture_output=True, text=True)
    rc = subprocess.run([sys.executable, str(TOOL), "--site", str(site),
                         "--check", str(out / "results.json")],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout + rc.stderr
    assert "results.json match" in rc.stdout

    (out / "results.json").write_text(json.dumps({"tampered": True}))
    rc = subprocess.run([sys.executable, str(TOOL), "--site", str(site),
                         "--check", str(out / "results.json")],
                        capture_output=True, text=True)
    assert rc.returncode == 1
    assert "MISMATCH" in rc.stdout


# --- live census anchor -------------------------------------------------

def test_live_site_is_clean_at_both_viewports():
    """The measured claim: every pageset cell (2 viewports x roster),

    H.264 decode failures on the codec-less bundled Chromium are
    ``media_advisories`` (an engine fact — playwright#7942), never
    defects; the codec-capable proof lives in
    ``test_live_h264_decodes_under_system_browser`` below."""
    report = vqa.audit(vqa.SITE)
    s = vqa.summarize(report)
    assert len(s["per_page"]) == 2 * len(vqa.page_list(vqa.SITE))
    assert s["clean"] is True, s["totals"]
    t = s["totals"]
    assert t["page_overflow"] == 0 and t["uncontained"] == 0
    assert t["contrast"] == 0 and t["unresolved_contrast"] == 0
    assert t["media"] == 0, t
    assert t["console_errors"] == 0 and t["request_failures"] == 0
    assert isinstance(t["media_advisories"], int)
    # every advisory must carry its reason — no silent demotions
    for rec in report["results"].values():
        for a in rec.get("media_advisories") or []:
            assert a.get("reason") == "engine-no-h264-codec", a


def test_live_mobile_figures_are_scrollable_not_clipped():
    """Mobile case studies scroll their wide architecture figures."""
    report = vqa.audit(vqa.SITE)
    key = "mobile:case-studies/unified-kv-vulkan-inference-recovery.html"
    r = report["results"][key]
    assert r["uncontained"] == []
    assert r["scrollable"], "expected scrollable figures on mobile"
    assert r["viewport_width"] == 390


def test_readme_measured_summary_matches_live_runner():
    """W397 law: the README measured summary is live-derived, never prose.

    The fenced block under "## Measured result" must equal the canonical
    ``measured_line()`` the CLI prints from a FRESH live audit, and the
    scrollable-info range claim must equal the live mobile census — a
    README that drifts from the runner fails here (the wave-51 counts
    stayed stale through three pageset changes before this pin existed).
    """
    readme = (Path(__file__).resolve().parent / "README.md").read_text()
    block = readme.split("## Measured result", 1)[1].split("```")[1].strip()
    summary = vqa.summarize(vqa.audit(vqa.SITE))
    assert block == vqa.measured_line(summary), block
    mobile = [v["scrollable_info"] for k, v in summary["per_page"].items()
              if k.startswith("mobile:") and v["scrollable_info"]]
    lo, hi = min(mobile), max(mobile)
    assert f"{lo}-{hi} per page" in readme, (lo, hi)


# --- law: H.264 codec capability (playwright#7942) ----------------------

def _raw_with(video_error, h264):
    return {"vw": 1440, "docW": 1440, "elements": [], "text": [],
            "unresolved": [], "h264": h264,
            "media": [{"kind": "video", "src": "media/videos/x-30s.mp4",
                       "error": video_error}]}


def test_classify_demotes_decode_errors_when_engine_lacks_h264():
    """error 3 + canPlayType('') == '' -> advisory, never a defect."""
    rec = vqa.classify(_raw_with(3, ""))
    assert rec["media"] == []
    assert rec["media_advisories"] == [
        {"kind": "video", "src": "media/videos/x-30s.mp4", "error": 3,
         "reason": "engine-no-h264-codec"}]


def test_classify_keeps_decode_errors_when_engine_has_h264():
    """error 3 + canPlayType('probably') -> real defect (corrupt file)."""
    rec = vqa.classify(_raw_with(3, "probably"))
    assert [m["src"] for m in rec["media"]] == ["media/videos/x-30s.mp4"]
    assert rec["media_advisories"] == []


def test_classify_h264_missing_key_defaults_to_capable():
    """Old probe output (no h264 key) must not silently demote."""
    raw = _raw_with(3, "probably")
    del raw["h264"]
    rec = vqa.classify(raw)
    assert len(rec["media"]) == 1 and rec["media_advisories"] == []


SYSTEM_CHROMIUM = "/snap/bin/chromium"


def test_live_h264_decodes_under_system_browser():
    """The system Chromium (snap build, own codec bundle) MUST decode
    the live site's H.264 media without advisories — the bundled
    Playwright build lacks H.264 (W381 law). Retries on ProcessSingleton:
    a concurrent suite session can transiently hold the snap profile."""
    last: Exception | None = None
    for _ in range(4):
        try:
            report = vqa.audit(vqa.SITE, executable=SYSTEM_CHROMIUM)
            break
        except Exception as e:  # launch race, not an audit failure
            if "ProcessSingleton" not in str(e):
                raise
            last = e
            time.sleep(3)
    else:
        raise last
    media = sum(len(rec["media"]) for rec in report["results"].values())
    assert media == 0, f"system browser lost media: {media}"
    no_codec = [a for rec in report["results"].values()
                for a in rec.get("media_advisories") or []
                if a.get("reason") == "engine-no-h264-codec"]
    assert not no_codec, (
        f"H.264 advisories under system chromium: {no_codec[:4]}")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--allow-file-access-from-files"])
        yield b
        b.close()


# --- W399: kv-slo cliff explorer roster + note clamp ----------------------

def test_kv_slo_cliff_explorer_is_included_in_the_page_list(tmp_path):
    """W395-KVSL-EXPLORER-CELL consumed: membership pinned BOTH
    directions — the explorer's chart JS used to run outside the audit."""
    site = build_site(tmp_path / "s", "<p>hello there</p>", extra={
        "kv-slo-cliff-explorer.html": "<p>cliff explorer body</p>",
    })
    assert "kv-slo-cliff-explorer.html" in vqa.page_list(site)
    absent = build_site(tmp_path / "s2", "<p>hello there</p>")
    assert "kv-slo-cliff-explorer.html" not in vqa.page_list(absent)


def test_kv_slo_note_end_anchor_clamp_is_pinned():
    """W395-SVG-NOTE-REGRESSION-LAW consumed: the cliff note is 11.5px
    bold text inside a 760-unit viewBox; at 390px a start-anchored note
    would run past the right margin, so the clamp (end-anchor when the
    note would overflow) is load-bearing and pinned."""
    html = (vqa.SITE / "kv-slo-cliff-explorer.html").read_text()
    assert 'class="kvsl-note"' in html
    assert 'if (nx + 210 > W - MR) { na = "end"; nx = W - MR - 4; }' in html
    assert '" text-anchor="' in html and "+ na +" in html
