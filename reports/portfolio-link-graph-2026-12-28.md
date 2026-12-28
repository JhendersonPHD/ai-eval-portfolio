# W475 — Portfolio Link Graph CLI (dead-target + orphan analyzer)

Date: 2026-12-28 · Lane: l3-portfolio · Wave: 475 (mm4_ci_portfolio)

## Deliverable

- `scripts/portfolio_link_graph_cli.py` (370 L) — schema `l3-portfolio/link-graph-audit/v1`
- `scripts/test_portfolio_link_graph_cli.py` (26 offline tests, tiny `tmp_path` fixtures only)

## Laws

|Law|Class|Definition|
|---|---|---|
|G1_dead_target|error|in-site-class href resolving to nothing; dir links resolve via `dir/index.html` — a dir WITHOUT index.html is dead (404) on this raw Pages artifact, README neighbours counted in census|
|G2_orphan_page|error|HTML page unreachable from entry by live BFS edges — catches zero-inbound pages AND mutual islands (W247 L4 caught only zero-inbound)|
|G3_sink_page|warn|reachable non-entry page with zero live internal outbound links|
|G4_single_source_page|warn|in-degree exactly 1 — one deletion orphans the page|
|G5_deep_page|warn|BFS click depth > `--max-depth` (default 3)|

Census (never findings): `root_escape_census` (W247 owns the escape law),
`dir_readme_no_index_census` (dir links whose README renders only in GitHub's repo UI —
portability lens), `ref_forms` per attr:class.

Exit codes: 0 clean (warns allowed) · 1 G1/G2 errors, or warns under `--strict` · 2 usage/IO.
Flags: `--site-root --entry --json --out --strict --max-depth`. Determinism verified byte-equal.

## Live site run (`site/`, entry `index.html`)

rc=1 · 147 pages · 1258 live edges · 5 components · reachable 135 · depth hist {0:1, 1:111, 2:21, 3:2}

- **G1 = 8 (all from architecture-map.html)**: its 8 `oss-tools/<tool>/` directory links point at
  dirs holding README.md but NO index.html. The deploy is `actions/upload-pages-artifact` +
  `site/.nojekyll` (pages.yml) — a RAW file server: Jekyll is off, so neither `index.html`
  generation nor README-to-index rendering happens; the dir URL 404s. Live-probed
  `.../oss-tools/agent-zombie-trace/` → 404 (caveat: the deployed site is ~945 commits stale —
  even architecture-map.html itself 404s — so the config file, not the probe, is the decisive
  evidence). W247 `check_link_anchor_graph.py` misses ALL 8: its BFS only edges `.html` suffix
  hits and existence-checks the raw dir path via `Path.exists()` → dir exists → "live". First
  incumbent to flag them.
- **G2 = 12 — exactly matches the W247 L4 orphan census** (12 pages: cua-dpr-sticky-explorer,
  dom-action-replay-validator, eval-tier-cards, grounding-pareto-frontier,
  oss-tools/rag-injection-fuzz/rag-attack-matrix, oss-tools/status, page.html,
  pass-at-k-confidence-bands, phd-grant-eval-crosswalk, publication-impact-timeline,
  viewport-hitbox-margin-card, ztb-flame). Cross-check passes.
- **G3 = 2**: eval-cost-estimator.html, kv-slo-envelope-demo.html (reachable dead-ends).
- **G4 = 11** single-source pages — fragile inbound wiring.
- **G5 = 0** at max-depth 3.
- Components = 5: index + islands; the 12 orphans sit in 4 unreachable components (incl.
  `ztb-flame.html`/`page.html` mutual pairs — new detection vs W247).

## Bugs found while building (real, fixed, regression-tested)

1. `rel.lstrip("./")` strips a *charset*, silently absorbing `../outside.html` → `outside.html`
   (escape reported as plain dead target). Replaced with exact `.`/`..`-prefix test.
2. Dir links (`href="tool/"`) were existence-checked against the dir path: a dir with no
   index.html "exists" and passed, even though its URL 404s. Now resolved to `dir/index.html`
   or flagged G1. (An intermediate revision wrongly made README-only dirs a "deploy-dependent"
   pass class — disproved by reading pages.yml before commit.)

## Owner-gated (site changes; this wave is tooling only)

- 12 G2 orphans: link from a hub page or cut (W247 orphan pool decision still open).
- 8 architecture-map.html dir links 404 on Pages today: add `oss-tools/<tool>/index.html` per
  tool (or rewrite hrefs to `oss-tools/status.html`). Real production breakage, not cosmetic.
- 2 G3 sinks, 11 G4 single-source: navigation wiring choices.

## Verification

- `pytest scripts/test_portfolio_link_graph_cli.py -q` → 26 passed in 0.31s
- `ruff check --select F,E9` → clean
- Live rc=1; JSON byte-deterministic across two runs; text mode + `--strict` + rc2 bad-root exercised.
