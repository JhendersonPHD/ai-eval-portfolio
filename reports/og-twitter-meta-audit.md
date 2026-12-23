# Open Graph & Twitter card meta audit

- schema: `l3-portfolio/og-twitter-meta/v1`
- site root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
- pages scanned: 60 (skipped fragments: 1)
- findings: 0 | advisories: 2 (fallback/relative-image, never rc)

## Advisories (never move rc)

- `audit-scope-estimator.html` twitter_image_fallback - twitter:image absent; X falls back to og:image (line 12)
- `eval-cost-estimator.html` twitter_image_fallback - twitter:image absent; X falls back to og:image (line 12)
