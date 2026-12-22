#!/usr/bin/env python3
"""test_wave327_exec_summary_sheet.py — pins for tools/exec_summary_sheet_html.py.

Wave 147 (neon_1_ci_portfolio, 2026-12-22): printable executive-summary HTML
sheet for hiring panels. 9 tests over the module docstring's laws:
EXTRACTION (reuse of case_study_digest.extract), EXPLAINER (per-case
media/videos/*.mp4 first-match law), SITEMAP INDEX (<video:content_loc>
document order + dedupe), ZERO_CDN_ZERO_JS, PRINT (@media print +
print-color-adjust + break-inside), DETERMINISM (byte-identical reruns),
LEAK (no /home/ paths), rc laws (0/1/2), and a real-site dogfood.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "exec_summary_sheet_html.py"
CASE_STUDIES = sorted((REPO / "site" / "case-studies").glob("*.html"))
REAL_SITEMAP = REPO / "site" / "sitemap.xml"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


TOOL_MOD = _load("exec_summary_sheet_html", TOOL)
DIGEST_MOD = _load("case_study_digest", REPO / "tools" / "case_study_digest.py")

CASE_A = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Alpha doc title</title>
<meta name="description" content="Alpha abstract line.">
</head><body>
<h1>Alpha Study</h1>
<video poster="../media/videos/alpha-poster.webp"
 src="../media/videos/alpha-30s.mp4"></video>
<dl class="metrics"><dt>Latency</dt><dd>42 ms</dd><dt>Accuracy</dt><dd>0.97</dd></dl>
<p>Body copy that must NOT become the abstract.</p>
<a href="../index.html">Home</a>
</body></html>
"""

CASE_B = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Beta doc title</title>
</head><body>
<h1>Beta Study</h1>
<ul class="metrics"><li>12 problems</li><li>70 trials each</li></ul>
<a href="../adversarial-guardrail-rag-eval.html">Guardrail eval</a>
<a href="../adversarial-guardrail-rag-eval.html">Guardrail eval</a>
</body></html>
"""

SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
 xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">
  <url>
    <loc>https://jonathonhendersonphd.com/x.html</loc>
    <video:content_loc>https://jonathonhendersonphd.com/media/videos/one-30s.mp4</video:content_loc>
  </url>
  <url>
    <loc>https://jonathonhendersonphd.com/y.html</loc>
    <video:content_loc>https://jonathonhendersonphd.com/media/videos/two-30s.mp4</video:content_loc>
    <video:content_loc>https://jonathonhendersonphd.com/media/videos/one-30s.mp4</video:content_loc>
  </url>
</urlset>
"""


def _fixture(tmp_path: Path):
    a = tmp_path / "alpha.html"
    b = tmp_path / "beta.html"
    s = tmp_path / "sitemap.xml"
    a.write_text(CASE_A, encoding="utf-8")
    b.write_text(CASE_B, encoding="utf-8")
    s.write_text(SITEMAP, encoding="utf-8")
    return a, b, s


def _run(tmp_path, argv):
    out = tmp_path / "sheet.html"
    rc = TOOL_MOD.main([str(x) for x in argv] + ["--out", str(out)])
    return rc, (out.read_text(encoding="utf-8") if out.exists() else "")


def _json(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = TOOL_MOD.main([str(x) for x in argv] + ["--json"])
    return rc, buf.getvalue()


def test_extraction_parity_with_case_study_digest(tmp_path):
    """EXTRACTION law: cards come from case_study_digest.extract verbatim."""
    a, b, _ = _fixture(tmp_path)
    rc, sheet = _run(tmp_path, [a, b])
    assert rc == 0
    for path in (a, b):
        card = DIGEST_MOD.extract(path)
        assert card["title"] in sheet          # h1, not <title>
        assert card["abstract"] in sheet       # meta description
        for k, v in card["metrics"]:
            assert "<dt>%s</dt><dd>%s</dd>" % (k, v) in sheet
        for text, href in card["links"]:
            assert '<a href="%s">%s</a>' % (href, text) in sheet
    # CASE_B links are deduped by the (text, href) law -> one <li>
    # (each link renders the href twice: <a href> + <code>, so count the li)
    assert sheet.count(">Guardrail eval</a>") == 1


def test_explainer_law_first_media_video_mp4(tmp_path):
    """EXPLAINER law: per-case first media/videos/*.mp4, verbatim relative."""
    a, b, _ = _fixture(tmp_path)
    rc, sheet = _run(tmp_path, [a, b])
    assert rc == 0
    assert "30s explainer: <code>../media/videos/alpha-30s.mp4</code>" in sheet
    # CASE_B has no video -> its card carries no explainer row
    assert sheet.count("30s explainer:") == 1


def test_sitemap_index_law_order_and_dedupe(tmp_path):
    """SITEMAP law: content_loc URLs in document order, deduped; omitted
    when --sitemap is absent."""
    a, b, s = _fixture(tmp_path)
    rc, sheet = _run(tmp_path, [a, b, "--sitemap", s])
    assert rc == 0
    one = "https://jonathonhendersonphd.com/media/videos/one-30s.mp4"
    two = "https://jonathonhendersonphd.com/media/videos/two-30s.mp4"
    i_one, i_two = sheet.index(one), sheet.index(two)
    assert i_one < i_two                       # document order
    assert sheet.count(one) == 1               # deduped
    assert "30s explainer video index" in sheet
    rc2, sheet2 = _run(tmp_path, [a, b])
    assert rc2 == 0 and "video index" not in sheet2


def test_zero_cdn_zero_js_law(tmp_path):
    a, b, s = _fixture(tmp_path)
    rc, sheet = _run(tmp_path, [a, b, "--sitemap", s])
    assert rc == 0
    for banned in ("<script", "<link ", "@import", "url("):
        assert banned not in sheet
    assert "<style>" in sheet


def test_print_law(tmp_path):
    a, b, _ = _fixture(tmp_path)
    rc, sheet = _run(tmp_path, [a, b])
    assert rc == 0
    assert "@media print" in sheet
    assert "print-color-adjust:exact" in sheet
    assert "break-inside:avoid" in sheet


def test_determinism_byte_identical(tmp_path):
    a, b, s = _fixture(tmp_path)
    _, sheet1 = _run(tmp_path, [a, b, "--sitemap", s])
    out2 = tmp_path / "sheet2.html"
    rc = TOOL_MOD.main([str(a), str(b), "--sitemap", str(s),
                        "--out", str(out2)])
    assert rc == 0
    assert sheet1 == out2.read_text(encoding="utf-8")
    # --json payload is stable across runs too
    rc1, j1 = _json([a])
    rc2, j2 = _json([a])
    assert rc1 == rc2 == 0
    assert j1 == j2
    payload = json.loads(j1)
    assert payload["schema"] == "l3-portfolio/exec-summary-sheet/v1"
    assert payload["n_cases"] == 1
    assert payload["cases"][0]["explainer"] == "../media/videos/alpha-30s.mp4"


def test_rc_laws(tmp_path):
    a, b, _ = _fixture(tmp_path)
    # rc 0 rendered
    assert TOOL_MOD.main([str(a), "--out", str(tmp_path / "o0.html")]) == 0
    # rc 1 bad extension
    bad = tmp_path / "notes.txt"
    bad.write_text("x", encoding="utf-8")
    assert TOOL_MOD.main([str(bad)]) == 1
    # rc 1 missing file
    assert TOOL_MOD.main([str(tmp_path / "ghost.html")]) == 1
    # rc 1 unreadable sitemap (fail-closed)
    assert TOOL_MOD.main([str(a), "--sitemap",
                          str(tmp_path / "no-such.xml")]) == 1
    # rc 2 zero inputs, header-only sheet still emitted
    out2 = tmp_path / "empty.html"
    rc = TOOL_MOD.main(["--out", str(out2)])
    assert rc == 2
    text = out2.read_text(encoding="utf-8")
    assert "<h1>" in text
    assert "0 key case studies" in text


def test_leak_law_no_home_paths(tmp_path):
    a, b, s = _fixture(tmp_path)
    rc, sheet = _run(tmp_path, [a, b, "--sitemap", s])
    assert rc == 0
    assert "/home/" not in sheet
    assert "Source: alpha.html" in sheet        # basenames only


def test_dogfood_real_site(tmp_path):
    """All 6 real case-study pages + the real sitemap: rc 0, 6 cards,
    every card carries its 30s explainer, 14 index URLs, byte-stable."""
    assert len(CASE_STUDIES) == 6
    out = tmp_path / "dogfood.html"
    rc = TOOL_MOD.main([str(c) for c in CASE_STUDIES]
                       + ["--sitemap", str(REAL_SITEMAP), "--out", str(out)])
    assert rc == 0
    sheet = out.read_text(encoding="utf-8")
    assert sheet.count('<section class="card">') == 7   # 6 studies + index
    assert sheet.count("30s explainer:") == 6
    rcj, payload_json = _json([str(c) for c in CASE_STUDIES]
                              + ["--sitemap", str(REAL_SITEMAP)])
    assert rcj == 0
    payload = json.loads(payload_json)
    assert payload["schema"] == "l3-portfolio/exec-summary-sheet/v1"
    assert payload["n_cases"] == 6
    assert all(c["explainer"].endswith("-30s.mp4") for c in payload["cases"])
    assert len(payload["explainers"]) == 14
    # determinism on the real site
    out2 = tmp_path / "dogfood2.html"
    assert TOOL_MOD.main([str(c) for c in CASE_STUDIES]
                         + ["--sitemap", str(REAL_SITEMAP),
                            "--out", str(out2)]) == 0
    assert sheet == out2.read_text(encoding="utf-8")