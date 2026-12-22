# cs16-som-explorer

Interactive, self-contained HTML/CSS/SVG explorer for the CS16 coordinate-ruler &
Set-of-Marks grounding study. One file, zero CDN, no server — open `index.html`
in any browser.

## What it shows

- **Hit-rate progression** across the three grounding regimes on the deterministic
  120-target / 360-trial corpus (seed 42): raw pixel VLM **44.2%** (53/120) →
  normalized ruler **79.2%** (95/120) → ruler + Set-of-Marks **98.3%** (118/120),
  each with 95% Wilson score intervals.
- **Interactive filters** (target size standard/compact ≤28px, element class,
  placement region) recompute hit rates, Wilson CIs, and median/p95/worst error
  entirely client-side from the embedded trial data.
- **SoM overlay showcase** — schematic browser frame with 10 numbered marks,
  one per corpus element class (microsoft/SoM pattern).
- **DPR/viewport split** — honest static section: the offline geometry corpus has
  no DPR dimension, so device-class numbers (desktop vs mobile, n=96/wave) come
  from the live Qwen4-35B-A3B 3-node runs documented in
  `case-studies/coordinate-ruler-perceptual-gate.md`, clearly marked as not
  filter-recomputable.

## Data lineage

Embedded rows are a lossless compact encoding (`[regime, class, region, compact,
hit, err_px]`) of `runs/coordinate-ruler-perceptual-gate/raw/grounding_trials.jsonl`
(raw_sha256 `7df7f5b3f382`), produced by `eval_ruler_perceptual.py`. The smoke
check re-encodes the jsonl and asserts list equality — no transcription drift.

## Smoke check

```sh
python3 projects/cs16-som-explorer/smoke_check.py   # exit 0 + PASS line
```

Verifies zero-CDN (no external script/link/url refs), corpus shape (360 trials,
120/regime, 90/class, 120/region, hits 53/95/118, compact 10/36/58 of 60),
embedded==jsonl equality, 13 required DOM hooks, and lineage presence.

## Sibling surfaces

- `site/coordinate-ruler-perceptual-gate.html` — study page
- `site/playground.html#cs16-ruler` — playground entry
- `case-studies/coordinate-ruler-perceptual-gate.md` — full case study

## References

- SoM prompting: arxiv.org/abs/2310.11441 · github.com/microsoft/SoM
- R-VLM (region-aware GUI grounding): aclanthology.org/2025.findings-acl.501
- GUI-Actor (coordinate-free grounding): researchgate.net/publication/392372365
- Touch-target minimum sizes: zachswebdesigns.com touch-target guidelines
- ReFlow (touch interactions): arxiv.org/html/2207.07712v1