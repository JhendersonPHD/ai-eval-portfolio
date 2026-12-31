# Changelog

- Source: l3-portfolio/ai-eval-portfolio/tools/format_changelog_example.jsonl
- Schema: l3-portfolio/changelog/v1
- Census: records_total=5, records_valid=4, records_thin=1, months=2, feature=1, video=0, study=1, fix=1, infra=0

## December 2026 (1)

- **Study** — Wind-tunnel reliability study: 84.17% hit rate

## November 2026 (2)

- **Feature** — Rooftop confetti launcher telemetry dashboard: Live wind-tunnel and flight telemetry in one recruiter-readable view.
- **Fix** — OG image dims backfilled site-wide: All og:image metas now carry 1200x630 width/height.

## Findings (laws)

- record_bad_date @ L4 stat 11/28/2026: date '11/28/2026' is not YYYY-MM-DD
- record_duplicate @ L3 stat Rooftop confetti launcher telemetry dashboard: duplicate of an earlier record (date/kind/title) — dropped from the changelog
- record_json_invalid @ L6 stat {oops: line is not a JSON object

## Advisories (rc-neutral)

- record_thin @ L5: milestone has no body — a bare title with no payoff

Verdict: 3 finding(s), 1 advisory(ies) - rc 1
