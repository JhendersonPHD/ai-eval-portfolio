# Public Housing & Grant Tracker + AI Readiness Toolkit

MIT-licensed, zero-dependency Python analytics library, CLI, and self-contained interactive browser dashboard for tracking federal HUD, Washington State Department of Commerce, WSHFC LIHTC/Bond, DOE Weatherization, and USDA Rural housing grants.

> **Illustrative Data Notice:** The bundled 14-grant catalog combines real public program metadata (Assistance Listing Numbers / CFDA codes, statutory authorities, match structures, and compliance frameworks) with **synthetic illustrative dollar amounts, timelines, and agency readiness scores**. It contains zero real agency records and zero personally identifiable information (PII).

## Modules

- `models.py` — Typed dataclasses (`GrantRecord`, `AgencyProfile`, `EligibilityScore`, `BurnProjection`, `UrgencyAssessment`, `ValidationReport`) and schema constants.
- `catalog.py` — 14-grant illustrative HUD & WA Commerce housing grant catalog and demo PHA readiness profile.
- `analytics.py` — Six-axis AI readiness & eligibility scoring, deterministic deadline urgency bucketing, draw-down burn rate & recapture risk projections, and pipeline funnel summaries.
- `io_validator.py` — Strict CSV/JSON import/export round-tripping with schema bounds and PII guardrails.
- `cli.py` — Zero-dependency CLI (`summary`, `score`, `deadlines`, `burn`, `validate`, `export`).

## Quickstart

```bash
# Portfolio summary JSON
python3 -m tools.grant_tracker summary

# Ranked AI readiness & eligibility scores
python3 -m tools.grant_tracker score --min-score 75

# Urgent deadlines within 30 days
python3 -m tools.grant_tracker deadlines --days 30

# Active grants with recapture risk
python3 -m tools.grant_tracker burn --risk-only

# Validate a custom CSV or JSON file
python3 -m tools.grant_tracker validate tools/grant_tracker/data/sample_catalog.json

# Run unit tests
pytest --noconftest -q tools/grant_tracker/
```

## Interactive Dashboard

Open `site/grant-tracker/index.html` directly in any modern browser (zero external CDN requests). Includes dark/light mode, interactive SVG funding funnel, draw-down burn gauges, compliance deadline Gantt timeline, 6-axis AI eligibility radar, live agency readiness simulator, CSV/JSON import/export, and print-ready Executive Briefing View.

## License

MIT — see [`LICENSE`](./LICENSE).
