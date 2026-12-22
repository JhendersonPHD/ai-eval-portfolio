# Social card parity (OpenGraph vs Twitter/X)

Schema: `l3-portfolio/social-card-parity/v1`
Root: `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site`
Pages scanned: 53 | skipped fragments: 1 | findings: 9

## Laws

- T1 twitter_title_missing
- T2 twitter_title_mismatch
- T3 twitter_description_mismatch
- T4 twitter_image_missing
- T5 twitter_image_mismatch
- T6 twitter_card_missing
- T7 twitter_card_invalid
- T8 card_large_without_image
- T9 og_title_missing
- T10 og_image_missing

## Findings by law

- T2 twitter_title_mismatch: 2
- T3 twitter_description_mismatch: 5
- T4 twitter_image_missing: 2

## Findings

| page | finding |
|---|---|
| audit-scope-estimator.html | T2 twitter_title_mismatch: og='Audit Scope Estimator — pick Starter / Production / Retainer | Jonathon Henderson, PhD' twitter='Audit Scope Estimator — Starter / Production / Retainer' |
| audit-scope-estimator.html | T3 twitter_description_mismatch: og='Interactive scope estimator: answer three questions (pages, audit depth, cadence) and get a recommended audit tier — Starter, Production, or Retainer — with a fixed price, what is included, and the reasoning. Zero dependencies, offline, Obsidian palette.' twitter='Three questions in, one recommended audit tier + price + reasoning out. Zero dependencies, offline, deterministic.' |
| audit-scope-estimator.html | T4 twitter_image_missing: og='https://jonathonhendersonphd.com/media/reel-poster.webp' |
| eval-cost-estimator.html | T2 twitter_title_mismatch: og='Eval Cost Estimator — what one LLM-judge eval run costs | Jonathon Henderson, PhD' twitter='Eval Cost Estimator — what one LLM-judge eval run costs' |
| eval-cost-estimator.html | T3 twitter_description_mismatch: og='Interactive estimator: dataset size, average tokens, judge calls per item and model rates in; generation cost, judge cost, total, cost per item, judge share of total and items-within-budget out. Self-contained, offline, zero CDN, deterministic.' twitter='Cost = calls × tokens per call × price per token. Estimate a full LLM-judge eval run — generation and judge — plus budget capacity, offline and deterministic.' |
| eval-cost-estimator.html | T4 twitter_image_missing: og='https://jonathonhendersonphd.com/media/reel-poster.webp' |
| index.html | T3 twitter_description_mismatch: og='36 case studies, 14/14 byte-exact repro harnesses, 498 offline checks. Judge κ calibration, 9-pool quota routing, live CUA grounding and frontier 2026 systems — every number traces to a committed artifact.' twitter='36 case studies, 14/14 byte-exact repro harnesses, 498 offline checks. Every number traces to a committed artifact.' |
| phd-grant-eval-crosswalk.html | T3 twitter_description_mismatch: og='Obsidian-styled crosswalk mapping Ph.D. research and federal/state grant reporting rigor onto the AI evaluation controls that enforce them: golden sets, judge calibration, contamination control, offline deterministic harnesses.' twitter='Obsidian-styled crosswalk mapping Ph.D. research and federal/state grant reporting rigor onto the AI evaluation controls that enforce them.' |
| publication-impact-timeline.html | T3 twitter_description_mismatch: og='Recruiter-ready timeline: Ph.D. research training, NSF-funded faculty years, 8 years of grant compliance under statutory audit, and audit-grade AI evaluation systems — each era linked to the artifacts that prove it.' twitter='Ph.D. research, NSF-funded faculty years, grant compliance under statutory audit, and audit-grade AI evaluation systems — one timeline, every claim linked.' |

## Skipped (no `<html>` tag)

- page.html
