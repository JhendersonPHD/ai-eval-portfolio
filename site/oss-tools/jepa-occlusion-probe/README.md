# jepa-occlusion-probe

[![Version](https://img.shields.io/badge/version-v0.1.0-0ea5e9.svg)](pyproject.toml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-10b981.svg)](LICENSE)
[![Dependencies: 0](https://img.shields.io/badge/dependencies-0%20%28stdlib%29-10b981.svg)](pyproject.toml)
[![Tests: 79 passing](https://img.shields.io/badge/tests-79%20passing-10b981.svg)](tests/)

**Occlusion-cosine drift + RankMe dimensional-collapse probe for JEPA-style
representation encoders — zero-dependency Python, zero-CDN HTML report.**

Part of the `oss-tools` shelf: one runnable, installable, MIT-licensed package
per idea, stdlib-only, offline. No numpy, no pandas, no network at runtime.

## Why occlusion + RankMe

- **Occlusion robustness.** A self-supervised encoder (JEPA-family, He et al.
  2022) should keep its embedding stable when part of the input is occluded.
  The probe sweeps occlusion rates 0–80 % (step 10) and records
  `cosine(unoccluded embedding, occluded embedding)` per rate.
  **Drift** = `1 − cosine`, quantized HALF_UP to 2 decimals.
- **Dimensional collapse.** Cosine alone misses rank collapse: an encoder can
  keep high cosine while its effective rank shrinks toward 1. **RankMe**
  (Garrido et al., arXiv 2303.07276, 2023) estimates effective rank as
  `exp(H(p))` where `p` is the normalized *squared* spectrum of the
  representation covariance — scale-invariant, `H` = Shannon entropy (nats).
- **Rank ratio.** `effrank(max rate) / effrank(0)` summarizes collapse:
  `1.0` = no collapse, small = the encoder lost dimensions under occlusion.

A model **passes** only when *both* laws hold at its worst observed occlusion
rate; the ratio law can block a model whose cosine looks fine.

## Session schema

```json
{
  "suite": "my-suite",
  "probes": [
    { "probe_id": "p1", "model_label": "jepa-base",
      "occlusion": 40, "cosine": 0.93,
      "spectrum": [1.0, 0.85, 0.7, 0.55, 0.42, 0.3, 0.2, 0.12] }
  ]
}
```

- `occlusion`: int in `{0, 10, …, 80}` — one probe per (model, rate); order in
  the file is irrelevant (output is sorted, rendering is deterministic).
- `cosine`: float in `[-1, 1]`.
- `spectrum`: OPTIONAL, `>= 2` strictly positive, non-increasing floats
  (a singular-value profile). Probes without it skip RankMe.
- Extra keys are tolerated; anything malformed raises `SessionError`.

## Decision ladder (per model, at its worst observed rate)

| decision | condition (AND both) |
|---|---|
| `pass`  | `cos_end >= pass_cos` **and** `ratio` is None or `>= pass_ratio` |
| `warn`  | `cos_end >= warn_cos` **and** `ratio` is None or `>= warn_ratio` |
| `block` | otherwise |

Defaults: `pass_cos 0.80`, `warn_cos 0.60`, `pass_ratio 0.60`,
`warn_ratio 0.35` (thresholds validate `0 <= x <= 1`, `warn <= pass`).
`rank_ratio` is None when no spectrum, no rate-0 probe, or the worst rate is 0.
Session decision = worst per-model decision. Exit codes: `0` pass, `1` warn,
`2` block, `64` usage.

## Quickstart

```bash
pip install .                       # stdlib only; installs CLI `jepa-occlusion-probe`
jepa-occlusion-probe --fixture --out report.html --json-out summary.json
# or pipe a session on stdin:
cat my_session.json | jepa-occlusion-probe -
```

The demo fixture (`jepa-occlusion-demo`, 2 models × 9 rates) ships inside the
package: `jepa-base` stays robust (cos@80 = 0.86, rank ratio 0.93 → pass) while
`jepa-weak` collapses (cos@80 = 0.41, ratio 0.65 → block) ⇒ session exit `2`.

The HTML report is a single self-contained file: inline CSS, two inline SVG
drift curves (one polyline per model), RankMe bars, threshold annotations, and
the decision banner. No CDN links, no JavaScript, no webfonts.

Full tutorial with verified CLI output — schema rules, the full
pass/warn/block ladder, the usage-error catalog, CI recipes, and a
paste-ready 30-second blog draft: [`TUTORIAL.md`](TUTORIAL.md).

## Library API

```python
from jepa_occlusion_probe import evaluate, rankme, render_html, render_json
report = evaluate(session_dict)          # Report; .models, .probes, .decision
doc = render_html(report)                # str, zero-CDN
js  = render_json(report)                # str, sorted keys, trailing newline
rankme([1.0, 0.5, 0.2])                  # float effective rank
```

## Development

```bash
python -m pytest tests/test_jepa_occlusion_probe.py -q   # single-file suite, no full-repo sweep
ruff check src tests
```

## References

- Alexandre Garrido et al., *RankMe: Effective Rank for Measuring
  Dimensional Collapse in Contrastive Learning*, arXiv 2303.07276 (2023).
- Mahmoud Assran et al., *A Data-and Model-Augmentation Baseline for Masked
  Siamese JEPA*, arXiv 2301.08247 (2023) — occlusion-style evaluation context.
- Margrie et al. emergentmind JSSL topic survey (2025) — collapse ↔ rank
  relationship in joint-embedding architectures.

## License

MIT — see [LICENSE](LICENSE).
