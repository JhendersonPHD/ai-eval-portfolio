#!/usr/bin/env python3
"""test_wave450_verify_block_pins.py — Portfolio PF-4 verification pins.

Covers:
  1. All 6 flagship case studies under site/case-studies/ ship a crisp
     "Verify this number in 60 seconds" trust block referencing a real
     committed repo artifact, an exact runnable local command, and an
     accessible Copy command button (aria-live="polite", >=44px tap target,
     :focus-visible, prefers-reduced-motion).
  2. Zero third-party origins introduced across the touched pages.
  3. site/recruiter-pack.html ships a "Print / Save 2-Page PDF" button and
     a clean @media print layout that renders within <= 2 US Letter pages
     with name, top 5 verified flagship numbers with real artifact paths,
     and contact details — verified live via Playwright over an ephemeral
     localhost server with 0 console/page/HTTP errors.
  4. site/proof-matrix.html links cleanly to recruiter-pack.html (2-Page PDF).
"""

from __future__ import annotations

import html
import http.server
import importlib.util
import re
import socketserver
import subprocess
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
CS = SITE / "case-studies"

EXPECTED_STUDIES = {
    "unified-kv-vulkan-inference-recovery.html": (
        "README.md",
        "18.69 GiB",
    ),
    "rdna4-moe-speculative-inference-failover.html": (
        "runs/moe-kv-slo-eval/results.json",
        "1234.9 370.6 80.8",
    ),
    "zero-flicker-viseme-motion-graph-avatar.html": (
        "README.md",
        "Wang-SSIM >= 85.0",
    ),
    "streaming-voice-vision-taint-a11y-verification.html": (
        "case-studies/case-study-24-fishstream-ttfa-wcag.md",
        "275 ms",
    ),
    "qwen4-3toad-mtp-cache-agent914.html": (
        "runs/moe-kv-slo-eval/results.json",
        "43.61 2949120",
    ),
    "realtime-multimodal-agent-chat-and-fleet-orchestration.html": (
        "case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md",
        "37.05",
    ),
}

TOUCHED_PAGES = (
    [CS / name for name in sorted(EXPECTED_STUDIES)]
    + [SITE / "recruiter-pack.html", SITE / "proof-matrix.html"]
)


def _load_third_party_checker():
    tool = REPO / "scripts" / "check_third_party_origins.py"
    spec = importlib.util.spec_from_file_location("tpo_pf4_w450", tool)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _serve_site():
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(SITE), **kwargs)

        def log_message(self, format, *args):  # noqa: A002
            pass

    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


def test_all_six_case_studies_have_verify_block_and_real_artifacts():
    for filename, (artifact_rel, expected_out) in EXPECTED_STUDIES.items():
        page = CS / filename
        assert page.is_file(), f"missing case study: {page}"
        text = page.read_text(encoding="utf-8")

        assert text.count('class="pf4-verify"') == 1, filename
        assert "Verify this number in 60 seconds" in text, filename
        assert '<script src="../pf4-verify.js" defer></script>' in text, filename

        block_m = re.search(
            r'<section class="pf4-verify".*?</section>', text, re.S
        )
        assert block_m, f"pf4-verify block missing in {filename}"
        block = block_m.group(0)

        assert f"<code>{artifact_rel}</code>" in block, (filename, artifact_rel)
        assert (REPO / artifact_rel).is_file(), f"artifact missing on disk: {artifact_rel}"

        assert 'role="status" aria-live="polite"' in block, filename
        cmd_m = re.search(r'<pre class="pf4-cmd"><code>(.*?)</code></pre>', block, re.S)
        btn_m = re.search(r'data-copy-cmd="([^"]+)"', block)
        assert cmd_m and btn_m, filename

        cmd_code = html.unescape(cmd_m.group(1)).strip()
        cmd_attr = html.unescape(btn_m.group(1)).strip()
        assert cmd_code == cmd_attr, (filename, cmd_code, cmd_attr)
        assert 'type="button"' in block and 'class="pf4-copy-btn"' in block, filename

        proc = subprocess.run(
            cmd_code,
            shell=True,
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, (filename, cmd_code, proc.stderr)
        assert expected_out in proc.stdout, (filename, expected_out, proc.stdout[:300])


def test_pf4_css_a11y_and_token_pins():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    w330_pos = css.index("W330 case-study breadcrumb")
    after_w330 = css[w330_pos:]
    assert "PF-4:" in after_w330
    assert not re.search(r"#[0-9a-f]{3,8}\b", after_w330, re.I), (
        "PF-4 rules after W330 must use var(--*) tokens only"
    )
    pf4_css = css[css.index("/* PF-4:"):]
    assert "min-height:44px" in pf4_css
    assert ":focus-visible" in pf4_css
    assert "prefers-reduced-motion:reduce" in pf4_css
    assert ".pf4-copy-btn,.pf4-status{display:none!important}" in pf4_css


def test_zero_third_party_origins_introduced():
    tpo = _load_third_party_checker()
    for path in TOUCHED_PAGES:
        src = path.read_text(encoding="utf-8")
        res = tpo.audit_html(src, str(path.relative_to(SITE)))
        assert res["findings"] == [], (path.name, res["findings"])
        assert res["origins"] == [], (path.name, res["origins"])


def test_recruiter_pack_and_proof_matrix_print_markup():
    rp = (SITE / "recruiter-pack.html").read_text(encoding="utf-8")
    assert "Print / Save 2-Page PDF" in rp
    assert 'data-print-page="true"' in rp
    assert "rp-print-brand" in rp
    assert "rp-print-flagships" in rp
    assert "rp-print-contact" in rp
    assert "Jonathon Henderson, PhD" in rp
    assert "mailto:jhendersonphd@gmail.com" in rp

    for artifact in (
        "runs/moe-kv-slo-eval/results.json",
        "case-studies/case-study-24-fishstream-ttfa-wcag.md",
        "case-studies/case-study-26-realtime-multimodal-agent-chat-and-fleet-orchestration.md",
        "README.md",
    ):
        assert artifact in rp, f"missing artifact reference in recruiter-pack: {artifact}"
        assert (REPO / artifact).is_file(), f"missing artifact file: {artifact}"

    pm = (SITE / "proof-matrix.html").read_text(encoding="utf-8")
    assert 'href="recruiter-pack.html"' in pm
    assert "2-Page PDF" in pm


def test_playwright_recruiter_pack_pdf_and_copy_button():
    pw_mod = pytest.importorskip("playwright.sync_api")
    httpd, port = _serve_site()
    try:
        base = f"http://127.0.0.1:{port}"
        with pw_mod.sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                # 1. Verify recruiter-pack.html print layout & <= 2 US Letter pages
                ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                page = ctx.new_page()
                console_errors: list[str] = []
                page_errors: list[str] = []
                http_errors: list[str] = []
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                page.on("response", lambda r: http_errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)

                page.goto(f"{base}/recruiter-pack.html", wait_until="load")
                page.wait_for_timeout(250)
                page.emulate_media(media="print")
                page.wait_for_timeout(200)

                assert page.locator(".nav").evaluate("e => getComputedStyle(e).display") == "none"
                assert page.locator(".pf-mobile-cta").evaluate("e => getComputedStyle(e).display") == "none"
                assert page.locator(".rp-print-brand").evaluate("e => getComputedStyle(e).display") != "none"
                assert page.locator(".rp-print-contact").evaluate("e => getComputedStyle(e).display") != "none"
                assert page.locator(".rp-print-flagships li").count() == 5

                pdf_bytes = page.pdf(format="Letter", print_background=True)
                page_count = len(re.findall(rb"/Type\s*/Page\b", pdf_bytes))
                assert 1 <= page_count <= 2, f"Expected <= 2 PDF pages, got {page_count}"

                assert console_errors == [], console_errors
                assert page_errors == [], page_errors
                assert http_errors == [], http_errors
                ctx.close()

                # 2. Verify copy button UX, tap target, focus ring & aria-live on CS 22
                cs_ctx = browser.new_context(viewport={"width": 1280, "height": 900})
                cs_page = cs_ctx.new_page()
                cs_console: list[str] = []
                cs_page_err: list[str] = []
                cs_http_err: list[str] = []
                cs_page.on("console", lambda m: cs_console.append(m.text) if m.type == "error" else None)
                cs_page.on("pageerror", lambda e: cs_page_err.append(str(e)))
                cs_page.on("response", lambda r: cs_http_err.append(f"{r.status} {r.url}") if r.status >= 400 else None)

                cs_page.goto(
                    f"{base}/case-studies/rdna4-moe-speculative-inference-failover.html",
                    wait_until="load",
                )
                cs_page.wait_for_timeout(200)
                btn = cs_page.locator(".pf4-copy-btn")
                assert btn.count() == 1
                box = btn.bounding_box()
                assert box and box["height"] >= 44 and box["width"] >= 44, box
                btn.focus()
                assert btn.evaluate("e => getComputedStyle(e).outlineStyle") == "solid"
                btn.click()
                cs_page.wait_for_timeout(150)
                status_text = cs_page.locator(".pf4-status").text_content() or ""
                assert status_text.strip() != "", "aria-live status must announce copy result"

                assert cs_console == [], cs_console
                assert cs_page_err == [], cs_page_err
                assert cs_http_err == [], cs_http_err
                cs_ctx.close()
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
