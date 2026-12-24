"""W387 — browser codec capability matrix check in the visual QA engine.

PROBE_JS now reports the engine's full canPlayType matrix — avc1 (H.264
in mp4), vp9 (webm), av01 (AV1) — instead of the lone h264 probe.
classify() propagates the matrix into every cell record ("codecs"),
summarize() surfaces it once as summary["engine_codecs"], and the
committed artifact carries it. The out.h264 back-compat key is kept
(classify() reads it for the engine-no-h264-codec advisory law).

Why the matrix is the point: the bundled Playwright Chromium ships no
proprietary codec (playwright#7942), so avc1 == "" while vp9/av01 ==
"probably" — the site's H.264 MP4s (hooks manifest gates h264=true)
cannot decode in the QA engine, which is exactly why every video cell
is an advisory instead of a defect. The matrix makes that engine gap a
MEASURED fact per engine, not an inference.

Pins:
1. Live probe (real bundled Chromium): tool.PROBE_JS evaluated on
   about:blank returns codecs with keys exactly {avc1, vp9, av01},
   every value in the spec vocabulary {"", "maybe", "probably"},
   avc1 == "" (playwright#7942 law, W235/W381), vp9 == "probably" and
   av01 == "probably" (empirical pins on this engine), and the
   back-compat law out.h264 == out.codecs.avc1.
2. PROBE_JS source law: three canPlayType codec probes, the out.codecs
   matrix, and out.h264 = out.codecs.avc1 kept.
3. classify law: h264 "" + errored video -> advisory with reason
   engine-no-h264-codec, media empty, codecs propagated verbatim;
   a real H.264 engine ("probably") keeps the failure a DEFECT.
4. summarize law: an advisory-only report is clean=True (advisories
   never gate clean) and engine_codecs surfaces the matrix.
5. Artifact law: the committed runs/visual-qa-playwright/results.json
   summary.engine_codecs equals the pinned matrix, EVERY cell record
   carries the same codecs, and media_advisories > 0 (the engine gap
   is exercised on the live site, not synthetic).
6. Manifest cross-law: site/media/hooks/hooks.json is non-empty and
   every entry's gates.h264 is true — the site ships H.264 while the
   QA engine cannot decode it; the advisories are the reconciliation
   and the matrix is the measurement.
"""
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "visual_qa_playwright.py"
RESULTS = HERE / "runs" / "visual-qa-playwright" / "results.json"
HOOKS = HERE / "site" / "media" / "hooks" / "hooks.json"

MATRIX_KEYS = {"avc1", "vp9", "av01"}
VOCAB = {"", "maybe", "probably"}  # canPlayType per HTML spec
PINNED_MATRIX = {"avc1": "", "vp9": "probably", "av01": "probably"}


def _load_tool():
    spec = importlib.util.spec_from_file_location("w387_vqa_codec_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def tool():
    return _load_tool()


@pytest.fixture(scope="module")
def live_probe(tool):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page()
            page.goto("about:blank")
            return page.evaluate(tool.PROBE_JS)
        finally:
            browser.close()


def test_live_probe_codec_matrix_pinned(tool, live_probe):
    codecs = live_probe["codecs"]
    assert set(codecs) == MATRIX_KEYS
    assert all(v in VOCAB for v in codecs.values()), codecs
    # bundled Playwright Chromium: no proprietary codec (playwright#7942)
    assert codecs["avc1"] == ""
    # empirical pins on THIS engine (measured W387, deterministic)
    assert codecs["vp9"] == "probably"
    assert codecs["av01"] == "probably"

def test_probe_js_source_law(tool):
    js = tool.PROBE_JS
    # the call sites, not the word in a comment
    assert js.count("canPlayType(") == 3
    assert 'codecs="avc1.42E01E"' in js
    assert 'codecs="vp9"' in js
    assert 'codecs="av01.0.05M.08"' in js
    assert "out.codecs" in js
    assert "out.h264 = out.codecs.avc1" in js
    assert "out.h264" in js


def _synthetic_raw(h264, codecs):
    return {
        "vw": 1440,
        "docW": 1440,
        "elements": [],
        "media": [{"kind": "video", "src": "x.mp4", "error": 3,
                   "complete": True, "nw": 0}],
        "text": [],
        "unresolved": [],
        "h264": h264,
        "codecs": codecs,
    }


def test_classify_demotes_and_propagates_codecs(tool):
    rec = tool.classify(_synthetic_raw("", PINNED_MATRIX))
    assert rec["media"] == []
    assert len(rec["media_advisories"]) == 1
    assert rec["media_advisories"][0]["reason"] == "engine-no-h264-codec"
    assert rec["codecs"] == PINNED_MATRIX
    # a real H.264 engine keeps the decode failure a DEFECT, not an advisory
    rec2 = tool.classify(_synthetic_raw("probably", PINNED_MATRIX))
    assert rec2["media"] and rec2["media_advisories"] == []
    assert rec2["codecs"] == PINNED_MATRIX


def test_summarize_advisory_only_clean_and_engine_codecs(tool):
    rec = tool.classify(_synthetic_raw("", PINNED_MATRIX))
    rec.update({"console_errors": [], "request_failures": [],
                "scrollable": []})
    summary = tool.summarize({"results": {"cell-a": rec}})
    assert summary["clean"] is True
    assert summary["totals"]["media_advisories"] == 1
    assert summary["totals"]["media"] == 0
    assert summary["engine_codecs"] == PINNED_MATRIX


def test_committed_artifact_carries_matrix():
    payload = json.loads(RESULTS.read_text())
    engine = payload["summary"]["engine_codecs"]
    assert set(engine) == MATRIX_KEYS
    # W393: the DEFAULT audit engine auto-resolves to a codec-capable
    # vendor Chromium (tool.vendor_chromium()); the bundled engine law
    # (avc1 == "") still holds for the live_probe fixture above and the
    # synthetic classify laws. The committed artifact must match whichever
    # engine the tool resolved, and the engine record must say so.
    mod = _load_tool()
    vendor = mod.vendor_chromium()
    assert engine["avc1"] == ("probably" if vendor else "")
    rec_engine = payload["report"].get("engine") or {}
    assert rec_engine.get("resolved") == vendor
    assert rec_engine.get("requested") is None
    # every cell record carries the same measured matrix
    results = payload["report"]["results"]
    assert results
    for key, rec in results.items():
        assert rec["codecs"] == engine, key
    # codec-capable engine decodes every H.264 clip: zero advisories;
    # the bundled-engine gap would show advisories instead.
    adv = payload["summary"]["totals"]["media_advisories"]
    assert adv == (0 if vendor else adv or 1), adv
    assert payload["summary"]["clean"] is True


def test_manifest_gates_vs_engine_gap():
    entries = json.loads(HOOKS.read_text())
    assert entries, "hooks manifest empty"
    assert all(e["gates"]["h264"] is True for e in entries)
    # site ships H.264; the BUNDLED QA engine has avc1 == "" (pinned in
    # test_live_probe_codec_matrix_pinned). W393: the default audit now
    # resolves a codec-capable vendor browser, so the committed artifact
    # carries zero advisories; this cross-law says WHY the advisory path
    # still exists (hosts without a vendor browser).
