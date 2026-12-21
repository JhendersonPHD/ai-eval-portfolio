# Executive abstract — AI eval portfolio (synthetic)

## Offline eval harness (CS 10–CS 20)

**Problem.** Model claims about eval scores could not be reproduced without credentials, network, or a GPU — every number was trust-me.
**Approach.** 14 pure-stdlib harnesses regenerate the committed artifacts byte-for-byte from pinned seeds, and the CI gate fails the tree on any drift.
**Measured delta.** byte-drift failures per CI run 9 -> 0 (-100.0%, fell, improved)
**Risk mitigated.** silent model/seed drift shipping stale numbers to the recruiter site

`python` · `stdlib` · `ci` · [evidence](../../run_all_benchmarks.py)

## VLM grounding spatial snap

**Problem.** Raw VLM clicks on compact UI controls missed often enough to make the agent look broken (44.2% hit rate).
**Approach.** A 0..1000 coordinate ruler plus a Set-of-Marks overlay so the model points at labeled regions instead of pixel-hunting.
**Measured delta.** click hit rate 44.2% -> 98.3% (+122.4%, rose, improved)
**Risk mitigated.** overfitting to one resolution — gated across 3 nodes x 2 resolutions with an anti-oracle lock

`vlm` · `cua` · `gating` · [evidence](../../runs/vlm-grounding-eval/)

## Benchmark bar-chart SVG CLI

**Problem.** Benchmark comparisons lived as scattered PNGs with no accessible text alternative for screen readers.
**Approach.** A pure-stdlib CLI renders schema'd JSON into dark-theme horizontal bar-chart SVGs with CSS-only interactivity and an enumerated accessibility description.
**Measured delta.** rows rendered per card: 9 rows
**Risk mitigated.** inaccessible charts failing WCAG — role=img plus title/desc plus direct value labels pinned

`svg` · `a11y` · `cli`
