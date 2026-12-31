# Draft GitHub Release Notes — `judge-drift-check` `v0.4.0`

> **Release status:** Draft staged locally (`0` git pushes, `0` public PyPI uploads). Ready for owner publish to `github.com/JhendersonPHD/judge-drift-check`.

## Highlights (`v0.4.0`)

- **Agreement summary chart** — `--summary-out summary.html` / `render_summary_html()` writes a compact static HTML companion: an inline-SVG forest plot of panel + pairwise alpha/kappa point estimates with seeded bootstrap CI whiskers, plus the rater-pair table. No `<script>`, no CDN, no remote refs — 6 chart pins assert it.
- **Agreement CI regression pins** — 6 new `test_agreement.py` laws lock the v0.3.0 agreement surface: alpha CI tutor-panel pins, 2-rater kappa subset behavior, bootstrap seed laws, and 90/95 CI nesting.
- **91 tests** (55 metrics/report/CLI + 30 agreement + 6 summary chart), ruff-clean, zero dependencies, same rc contract (`0` pass / `1` warn / `2` block / `64` usage).

## Verified Command Receipts

```text
$ judge-drift-check --version
judge-drift-check 0.4.0

$ judge-drift-check --fixture --out report.html
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204 | report report.html
# exit code: 2

$ python3 -m pytest -q
91 passed
```

## Owner Pre-Publish Checklist

- [ ] Push `v0.4.0` tag to the public repository (owner-gated; the `v0.2.0`/`v0.3.0` publishes are still pending).
- [ ] Configure PyPI Trusted Publishing (OIDC) and verify `pip install judge-drift-check==0.4.0` in a clean venv.