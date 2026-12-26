# Reduced-motion query-coverage audit (W221) — live site corpus

- schema: `l3-portfolio/reduced-motion-rules/v1`
- path: `site/`
- files: 83
- rules seen: 11167 · motion rules: 372 · self-guarded (no-preference): 2 · reduce blocks: 76 · covered: 332
- **findings: 41** (M1 x41, M2 x0, M3 x0) · advisories: 0

Laws: M1 animated rule with no effective reset in a recognized reduce
block (MDN Using_for_accessibility — duration-based 0.01ms resets
count; universal `*, *::before, *::after` compounds count) · M2 query
mentions the feature with an invalid value (only reduce/no-preference
exist per MDN; WAI WCAG22 C39) · M3 reduce block resets no needed family.

## Findings by file

- `site/landing.css` — 38 finding(s): M1@76, M1@160, M1@172, M1@178, M1@245, M1@310, M1@331, M1@410, M1@420, M1@486 …
- `site/maf-gates.css` — 3 finding(s): M1@43, M1@44, M1@61

## W356 comparison (why this exists)

- `site/landing.css`: W356 fires R1x7 R2x33 R3x1 (R3 on the MDN-valid
  `no-preference` block at line 1676); W221 fires M1x38 — the R3 false
  positive is gone, the 2 rules inside the no-preference block are
  self-guarded, and 21 selectors W356 missed coverage on are now
  correctly reported uncovered (verified: landing.css line 76 carries
  animation motion; its reduce blocks reset only .vlab-flow/.vlab-scanline).
- `site/a11y-landmark-motion-lab.css`: W356 fires R1x1 R2x5 on the MDN
  duration-threshold reset (131 such resets repo-wide); W221 fires 0 —
  universal compound + 0.01ms counts as effective.

