# Metric consistency audit

- Source: tools/check_metric_consistency_example.md
- Schema: l3-portfolio/metric-consistency/v1
- Census: summary_sections=1, summary_stats=10, stats_matched=8, stats_missing=1, unit_mismatches=1, body_numbers=10

## Findings (laws)

- stat_not_in_body @ L9 stat 91.5%: summary stat 91.5% appears nowhere in the body prose
- unit_mismatch @ L13 stat 72.0 pp: summary stat 72.0 pp carries unit 'pp' but the body writes the value as pct

## Advisories (rc-neutral)

- none

Verdict: 2 finding(s), 0 advisory(ies) - rc 1
