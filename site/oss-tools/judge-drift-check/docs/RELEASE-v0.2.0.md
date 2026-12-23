# Draft GitHub Release Notes — `judge-drift-check` `v0.2.0`

> **Release status:** Draft staged locally (`0` git pushes, `0` public PyPI uploads). Ready for owner publish to `github.com/JhendersonPHD/judge-drift-check`.

## Highlights (`v0.2.0`)

- **Zero-dependency LLM-judge reliability & drift auditor** (Python `>=3.9`, stdlib only, MIT licensed).
- **Four deterministic evaluation metrics:**
  - **A/B position-swap flips** (`POS-001` block `>25%`, `POS-002` warn `>10%`).
  - **Per-rater verbosity bias** (`VERB-001` block `>=0.80` on `>=5` judgments, `VERB-002` warn `>=0.65` on `>=3`).
  - **Krippendorff's alpha** (nominal inter-rater reliability with missing-data support; `REL-001` block `<0.667`, `REL-002` warn `<0.80`).
  - **New in `v0.2.0` — Checkpoint calibration drift** (`CAL-001` / `CAL-002`, `calibration_drift()`, `CheckpointDrift`, `BASELINE_CHECKPOINT`) plus per-rater position/verbosity inline-SVG charts and `TUTORIAL.md`.
- **Offline zero-CDN interactive HTML report (`--out`) + JSON summary (`--json-out`):** decision banner, metric cards, inline SVG charts, filterable swap-pair detail table, zero remote assets.
- **CI exit code contract:** `0` = pass, `1` = warn, `2` = block, `64` = usage/schema error.

## Install

```bash
# Local checkout (available now)
pip install .                          # or: pip install -e .

# PyPI (after owner publishes v0.2.0)
pip install judge-drift-check          # or: uv tool install judge-drift-check
```

## Verified Command Receipts

```text
$ judge-drift-check --version
judge-drift-check 0.2.0

$ judge-drift-check --fixture --out report.html
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, verbosity signals 1 | score 164 | report report.html
# exit code: 2

$ python3 -m pytest -q tests/
42 passed in 0.06s
```

## Owner Pre-Publish Checklist

- [ ] Create public GitHub repository `JhendersonPHD/judge-drift-check` and push `v0.2.0` tag.
- [ ] Configure PyPI Trusted Publishing (OIDC) and verify `pip install judge-drift-check` in a clean venv.
- [ ] Review `docs/H3_CLIP_STORYBOARD.md` (simplify internal SFW policy shorthand to public-facing copy if publishing `docs/`).
