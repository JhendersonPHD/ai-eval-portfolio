"""Wave 27 (PF-11) verification tests for Unified Cmd+K Site Search,
Flagship Hub Cross-Linking, and WCAG/Print Polish.

Offline, stdlib-only checks covering:
- site-search-index.js schema, coverage of runs/search-index/search_index.json,
  all 36 case studies (CS 01-36), and all Wave 17-25 flagship pages
- Every indexed href resolves to a real file under site/
- Zero external/third-party URLs and zero raw RFC1918 private LAN IPs
- index.html flagship hub cross-links & preserved data-owner-url placeholders
- All 9 mounted pages include site-search.css, site-search-index.js,
  site-search.js, and a [data-site-search-open] button with no inline onclick=
- site-search.js keyboard nav, ARIA dialog/listbox, focus trap & restoration
- site-search.css @media print suppression, prefers-reduced-motion, >=44px tap
  targets, and zero unused --ss-* custom properties
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
INDEX_JS = SITE / "site-search-index.js"
SEARCH_JS = SITE / "site-search.js"
SEARCH_CSS = SITE / "site-search.css"
BASE_SEARCH_JSON = ROOT / "runs/search-index/search_index.json"

MOUNTED_PAGES = [
    "index.html",
    "videos.html",
    "benchmark-playgrounds.html",
    "client-kit.html",
    "agent-safety-lab.html",
    "release-gate-sim.html",
    "playground.html",
    "audit.html",
    "recruiter-pack.html",
]

REQUIRED_FLAGSHIP_HREFS = [
    "index.html",
    "videos.html",
    "benchmark-playgrounds.html",
    "client-kit.html",
    "architecture-map.html",
    "agent-safety-lab.html",
    "release-gate-sim.html",
    "playground.html",
    "audit.html",
    "recruiter-pack.html",
    "audit-scope-estimator.html",
    "audit-sow.html",
]

RFC1918_RE = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3})\b"
)


def _load_search_index() -> dict:
    raw = INDEX_JS.read_text(encoding="utf-8")
    marker = "window.SITE_SEARCH_INDEX = "
    idx = raw.index(marker) + len(marker)
    payload = raw[idx:].strip()
    if payload.endswith(";"):
        payload = payload[:-1]
    return json.loads(payload)


def test_search_index_covers_base_runs_cs36_and_flagships():
    payload = _load_search_index()
    assert payload["schema"] == "l3-portfolio/site-search-index/v1"
    entries = payload["entries"]
    assert payload["count"] == len(entries) >= 60

    by_id = {e["id"]: e for e in entries}
    by_href = {e["href"]: e for e in entries}

    # All 6 canonical entries from runs/search-index/search_index.json
    base = json.loads(BASE_SEARCH_JSON.read_text(encoding="utf-8"))
    for item in base["entries"]:
        assert item["id"] in by_id, f"Missing base search-index entry: {item['id']}"
        assert by_id[item["id"]]["title"] == item["title"]

    # All Wave 17-25 flagship hubs & audit docs
    for href in REQUIRED_FLAGSHIP_HREFS:
        assert href in by_href, f"Missing flagship href in index: {href}"

    # All 36 case studies present (CS 01-36)
    cs_entries = [e for e in entries if e["category"] == "Case Study"]
    assert len(cs_entries) == 36
    cs_nums = set()
    for e in cs_entries:
        m = re.match(r"CS\s*(\d+)", e["title"])
        assert m, f"Case study title missing CS prefix: {e['title']}"
        cs_nums.add(int(m.group(1)))
    assert cs_nums == set(range(1, 37))

    # Every indexed href points to a real file under site/
    for e in entries:
        target = SITE / e["href"].split("#")[0].split("?")[0]
        assert target.is_file(), f"Broken indexed href: {e['href']} -> {target}"
        assert e["title"] and e["summary"] and isinstance(e["tags"], list) and e["tags"]


def test_zero_third_party_urls_and_no_rfc1918():
    for path in (INDEX_JS, SEARCH_JS, SEARCH_CSS):
        text = path.read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text, f"Absolute URL found in {path.name}"
        assert not RFC1918_RE.search(text), f"RFC1918 private IP found in {path.name}"


def test_index_html_flagship_crosslinks_and_owner_placeholders():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    for href in (
        "benchmark-playgrounds.html",
        "agent-safety-lab.html",
        "release-gate-sim.html",
        "architecture-map.html",
        "videos.html",
        "client-kit.html",
    ):
        assert f'href="{href}"' in html, f"index.html missing cross-link to {href}"

    # Preserve non-clickable data-owner-url placeholders
    assert html.count('data-owner-url=""') >= 2
    assert "owner-link-pending" in html


def test_all_nine_pages_mount_search_without_inline_onclick():
    for page in MOUNTED_PAGES:
        html = (SITE / page).read_text(encoding="utf-8")
        assert 'href="site-search.css"' in html, f"{page} missing site-search.css"
        assert 'src="site-search-index.js"' in html, f"{page} missing site-search-index.js"
        assert 'src="site-search.js"' in html, f"{page} missing site-search.js"
        triggers = re.findall(r"<button\b[^>]*data-site-search-open[^>]*>", html)
        assert triggers, f"{page} missing [data-site-search-open] trigger button"
        for btn in triggers:
            assert "onclick=" not in btn.lower(), f"Inline onclick found on search trigger in {page}"
            assert 'aria-controls="site-search-dialog"' in btn
            assert 'aria-haspopup="dialog"' in btn


def test_search_js_aria_keyboard_and_safety():
    js = SEARCH_JS.read_text(encoding="utf-8")
    for token in (
        'role", "dialog"',
        'aria-modal", "true"',
        'aria-labelledby", "ss-dialog-title"',
        'role", "combobox"',
        'role", "listbox"',
        'role", "option"',
        'aria-selected',
        'aria-activedescendant',
        'role", "status"',
        'aria-live", "polite"',
        '"ArrowDown"',
        '"ArrowUp"',
        '"Enter"',
        '"Escape"',
        '"Tab"',
        "metaKey",
        "ctrlKey",
        "lastFocused",
        ".focus()",
        "textContent",
    ):
        assert token in js, f"site-search.js missing required token: {token}"
    assert "innerHTML" not in js, "Avoid innerHTML in site-search.js"
    assert "onclick" not in js.lower(), "Avoid inline onclick in site-search.js"


def test_search_css_print_reduced_motion_tap_targets_and_tokens():
    css = SEARCH_CSS.read_text(encoding="utf-8")
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert "@media print" in css
    assert "display: none !important;" in css
    assert "min-height: 44px" in css
    assert "min-width: 44px" in css

    print_block = css.split("@media print", 1)[1]
    for sel in (".ss-trigger", ".ss-backdrop", ".ss-dialog"):
        assert sel in print_block, f"@media print must hide {sel}"

    declared = set(re.findall(r"(--ss-[a-z0-9-]+)\s*:", css))
    used = set(re.findall(r"var\((--ss-[a-z0-9-]+)\)", css))
    unused = declared - used
    assert not unused, f"Unused CSS custom properties in site-search.css: {sorted(unused)}"
