# Sitemap video-entry audit

- schema: `l3-portfolio/sitemap-video-entry/v1`
- tool: `sitemap_video_entry_cli.py`
- roots: /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures, /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/ops, /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site
- files scanned: 9 · sitemaps: 8 · without video: 6 · skipped non-sitemaps: 1 · video entries: 30
- prefixes seen: video
- findings: 2 · advisories: 115 · exit: 1

## Entries with findings or advisories

| file | entry | parent loc | findings | advisories |
| --- | --- | --- | --- | --- |
| `sitemap/sitemap.xml` | 3 | `https://x.example/d-empty.html` | V1 | - |
| `sitemap/sitemap.xml` | 4 | `https://x.example/e-bad.html` | V3 | - |

## Totals by law

| law | count |
| --- | --- |
| V1 | 1 |
| V3 | 1 |
| A3 (advisory) | 115 |
