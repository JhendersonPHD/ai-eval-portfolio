# Feed ↔ Site Parity Audit — 2026-12-24 (W250)

Tool: `scripts/check_feed_site_parity.py` (read-only, stdlib, no network, no clock).
Schema: `l3-portfolio/feed-site-parity-audit/v1`. Machine payload:
`reports/feed-site-parity-2026-12-24.json`.

## What it checks

Targets: `site/feed.xml` (Atom, 45 entries) + `site/sitemap.xml`
(sitemaps.org urlset, 81 `<url>`) auto-discovered from the site root; the host
law comes from `site/CNAME` (`jonathonhendersonphd.com`).

|Law|Statement|
|---|---|
|G1_duplicate_guid|second occurrence of a stripped, case-sensitive Atom `<id>` / RSS `<guid>` / sitemap `<loc>` inside one file (per-file independence; opaque ids and URLs compared identically)|
|K1_entry_without_identifier|entry with no guid/id/loc text|
|D1_bad_date|Atom `<published>`/`<updated>` MUST be ISO8601/RFC3339 **with offset**; RSS `<pubDate>`/`<lastBuildDate>` MUST be RFC822 (`email.utils` grammar); sitemap `<lastmod>` MUST be a W3C date/date-time. Feed-level dates judged with `entry="<feed>"`. Absent dates not judged|
|U1_url_not_on_disk|site-host URL whose percent-decoded path is not a file under the root (`/`→`index.html`, `/dir/`→`dir/index.html`)|
|U2_url_not_https|link/loc/enclosure URL (or non-opaque identifier) lacking `https://`|
|U3_url_path_escape|site-host URL with a `..` path segment (fail-closed)|
|A1_external_host|foreign-host URL census (github release-notes blobs — 2 hits, legitimate)|
|A2_page_uncovered|top-level `site/*.html` never named by any audited document (census, `--page-census`)|
|A3_lastmod_no_offset|sitemap naive datetime (advisory; Google accepts, W252 freshness rule prefers offset)|

Opaque identifiers (`urn:uuid:…`, `mailto:`) are exempt from URL resolution —
RSS guid/Atom id need not be URLs (validator.w3.org/feed); bare-relative
identifiers still fail U2 because feeds must publish absolute URLs.

## Live result

```
rc=0  findings=0  structural=0  advisories=8
entries audited: 126 (feed 45 + sitemap 81)
coverage: 75/81 top-level site pages named by feed/sitemap
A1_external_host=2   A2_page_uncovered=6
```

All 45 feed entry ids/links and all 81 sitemap locs on the canonical host
resolve to files on disk; every Atom date carries a UTC offset; no duplicate
identifiers. Uncovered pages: `judge-drift-rubric-tiebreak-explorer.html`,
`kv-slo-cliff-explorer.html`, `page.html`, `print-checklist.html`,
`rag-fuzz-multiturn-demo.html`, `ztb-flame.html` — census only (the feed is a
curated subset; `page.html` is the owner-gated untracked sibling from
W247/W248).

## Divergence from existing auditors (why a new tool)

- `tools/check_feed_validity.py` (W208): F1–F4 format laws on handed documents;
  never asks whether an entry URL exists on disk.
- `scripts/check_xml_feeds.py` (et6 W294): two fixed targets, https +
  uniqueness only; judges no date, no RSS, no filesystem resolution.
- `build_walkthrough_release_feed.py --check-sitemap` (W409 L6): builder
  self-check, not a standalone CLI over arbitrary feeds.

## Verification

- `pytest test_check_feed_site_parity.py -q` → **41 passed**
- siblings `test_check_feed_validity.py test_check_xml_feeds.py
  test_check_feed_items.py` → 150 passed (no regression)
- two-run `--json` byte-identical (`cmp`) → deterministic
- `ruff --select F821,E741` clean; `precommit_secret_gate.py` PASS (3 files,
  findings=0)

Grounding: RSS 2.0 spec (validator.w3.org/feed/docs/rss2.html), RFC 4287 §3.3
(id permalink law, date=RFC3339), sitemaps.org protocol §lastmod W3C datetime,
rssboard.org/rss-validator.
