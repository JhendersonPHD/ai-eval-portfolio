"""Wave 446: sitemap lastmod ISO-8601 validator.

Every <url> in site/sitemap.xml must have a unique loc on the single
canonical host, a present lastmod that parses as an ISO-8601 calendar
date (YYYY-MM-DD, not in the future), and a matching file on disk
under site/. The three showcase labs must be registered.
"""

import re
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
SITEMAP = SITE / "sitemap.xml"
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
HOST = "https://jonathonhendersonphd.com"
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHOWCASE_LABS = [
    "agent-eval-forensics-lab.html",
    "llm-serving-roofline-lab.html",
    "eval-tier-cards.html",
]


def _entries():
    root = ET.parse(SITEMAP).getroot()
    entries = []
    for url in root.findall("s:url", NS):
        entries.append({
            "loc": url.findtext("s:loc", namespaces=NS),
            "lastmod": url.findtext("s:lastmod", namespaces=NS),
            "changefreq": url.findtext("s:changefreq", namespaces=NS),
            "priority": url.findtext("s:priority", namespaces=NS),
        })
    return entries


def test_sitemap_parses_with_unique_single_host_locs():
    entries = _entries()
    assert len(entries) >= 100, f"only {len(entries)} entries"
    locs = [e["loc"] for e in entries]
    assert len(locs) == len(set(locs)), "duplicate locs"
    for loc in locs:
        assert loc.startswith(HOST + "/") or loc == HOST + "/", loc


def test_every_lastmod_is_valid_iso8601_date_not_future():
    today = date.today()
    for entry in _entries():
        lastmod = entry["lastmod"]
        assert lastmod, f"missing lastmod: {entry['loc']}"
        assert ISO_DATE.match(lastmod), f"not ISO-8601 date: {lastmod}"
        parsed = date.fromisoformat(lastmod)  # raises on 2026-13-40 etc.
        assert parsed <= today, f"future lastmod {lastmod}: {entry['loc']}"


def test_every_loc_has_matching_file_on_disk():
    for entry in _entries():
        relative = entry["loc"][len(HOST):].lstrip("/") or "index.html"
        assert (SITE / relative).is_file(), f"no file for {entry['loc']}"


def test_showcase_labs_registered_and_optional_fields_valid():
    locs = {e["loc"] for e in _entries()}
    for lab in SHOWCASE_LABS:
        assert HOST + "/" + lab in locs, lab
    for entry in _entries():
        if entry["changefreq"]:
            assert entry["changefreq"] in {
                "always", "hourly", "daily", "weekly", "monthly",
                "yearly", "never"}, entry
        if entry["priority"]:
            assert 0.0 <= float(entry["priority"]) <= 1.0, entry
