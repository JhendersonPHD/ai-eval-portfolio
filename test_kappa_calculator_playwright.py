"""PF-3 Playwright verification — Cohen's kappa calculator & estimator mailto.

Starts an ephemeral localhost HTTP server on port 0 serving ``site/``, drives
Chromium via Playwright across 390x844 mobile and 1440x900 desktop viewports,
asserts zero console/page/HTTP errors and 0px horizontal overflow, verifies
both 2x2 matrix and pasted-column kappa flows (incl. CS 07 degenerate paradox),
and verifies the audit scope estimator's "Send this scope" mailto: handoff.
"""
from __future__ import annotations

import functools
import http.server
import socketserver
import threading
import urllib.parse
from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002
        return


class _ReuseTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    allow_reuse_address = True
    daemon_threads = True


@pytest.fixture(scope="module")
def site_url():
    handler = functools.partial(_QuietHandler, directory=str(SITE))
    server = _ReuseTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _attach_error_collectors(page):
    console_errors = []
    page_errors = []
    bad_responses = []

    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("response", lambda resp: bad_responses.append((resp.status, resp.url)) if resp.status >= 400 else None)
    return console_errors, page_errors, bad_responses


@pytest.mark.parametrize("viewport", [{"width": 390, "height": 844}, {"width": 1440, "height": 900}])
def test_kappa_calculator_flows_and_layout(site_url, viewport):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport=viewport)
            console_errors, page_errors, bad_responses = _attach_error_collectors(page)

            page.goto(f"{site_url}/kappa-calculator.html", wait_until="networkidle")

            # Default CS 07 degenerate paradox fixture
            assert "100% client-side" in page.inner_text("body")
            assert "your labels never leave the browser" in page.inner_text("body")
            assert "0.000" in page.inner_text("#kc-kappa")
            assert page.inner_text("#kc-po").strip() == "1.000"
            assert page.inner_text("#kc-pe").strip() == "1.000"
            assert "degenerate" in page.inner_text("#kc-interp-box").lower()

            # Zero horizontal overflow
            overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            assert overflow <= 0, f"horizontal overflow {overflow}px at {viewport}"

            # 2x2 balanced preset
            page.click('button[data-preset="balanced"]')
            assert page.inner_text("#kc-po").strip() == "0.880"
            assert page.inner_text("#kc-pe").strip() == "0.502"
            assert "0.759" in page.inner_text("#kc-kappa")

            # Switch to Paste Columns mode and paste TSV prevalence paradox
            page.click("#kc-mode-paste")
            tsv_rows = ["human\tjudge"] + ["safe\tsafe"] * 45 + ["safe\tunsafe"] * 2 + ["unsafe\tsafe"] * 2 + ["unsafe\tunsafe"] * 1
            page.fill("#kc-paste-input", "\n".join(tsv_rows))
            assert page.inner_text("#kc-po").strip() == "0.920"
            assert page.inner_text("#kc-pe").strip() == "0.887"
            assert "0.291" in page.inner_text("#kc-kappa")
            assert "prevalence paradox" in page.inner_text("#kc-interp-box").lower()

            # Overflow still 0 after switching modes
            overflow_after = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            assert overflow_after <= 0, f"paste mode overflow {overflow_after}px at {viewport}"

            assert console_errors == [], console_errors
            assert page_errors == [], page_errors
            assert bad_responses == [], bad_responses
        finally:
            browser.close()


@pytest.mark.parametrize("viewport", [{"width": 390, "height": 844}, {"width": 1440, "height": 900}])
def test_estimator_mailto_handoff_and_layout(site_url, viewport):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport=viewport)
            console_errors, page_errors, bad_responses = _attach_error_collectors(page)

            page.goto(f"{site_url}/audit-scope-estimator.html", wait_until="networkidle")

            # Click Production preset (12 pages, ux+perf+a11y, monthly -> $2,020)
            page.click('button[data-preset="production"]')
            mailto_btn = page.locator("#ase-mailto")
            assert mailto_btn.inner_text().strip() == "Send this scope"
            href = mailto_btn.get_attribute("href")
            assert href is not None and href.startswith("mailto:jhendersonphd@gmail.com?")

            parsed = urllib.parse.urlparse(href)
            qs = urllib.parse.parse_qs(parsed.query)
            subject = qs["subject"][0]
            body = qs["body"][0]

            assert "Production Audit" in subject
            assert "$2,020" in subject
            assert "Pages / screens: 12" in body
            assert "ux, perf, a11y" in body
            assert "Cadence: monthly" in body
            assert "Tier base fee: $1,200" in body
            assert "12 × $40 = $480" in body
            assert "1.2× (3 tracks)" in body
            assert "$2,020" in body

            # Click Retainer preset and confirm dynamic update
            page.click('button[data-preset="retainer"]')
            href_ret = mailto_btn.get_attribute("href")
            qs_ret = urllib.parse.parse_qs(urllib.parse.urlparse(href_ret).query)
            assert "Retainer Audit" in qs_ret["subject"][0]
            assert "$1,250/mo" in qs_ret["subject"][0]
            assert "Pages / screens: 40" in qs_ret["body"][0]

            overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            assert overflow <= 0, f"estimator overflow {overflow}px at {viewport}"

            assert console_errors == [], console_errors
            assert page_errors == [], page_errors
            assert bad_responses == [], bad_responses
        finally:
            browser.close()
