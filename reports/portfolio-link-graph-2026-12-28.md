# W475 — Portfolio Link Graph CLI (dead-target + orphan analyzer)

Date: 2026-12-28 · Lane: l3-portfolio · Wave: 475 (mm4_ci_portfolio)

## Deliverable

- `scripts/portfolio_link_graph_cli.py` (363 L) — schema `l3-portfolio/portfolio-link-graph/v1`
- `scripts/test_portfolio_link_graph_cli.py` (26 offline tests, tiny `tmp_path` fixtures only)

## Laws

|Law|Class|Definition|
|---|---|---|
|G1_dead_target|error|in-site-class href resolving to a non-existent file (dir→`index.html` resolution included; dir with only README.md → deploy-dependent census, not G1)|
|G2_orphan_page|error|HTML page unreachable from entry by live BFS edges — catches zero-inbound pages AND mutual islands (W247 L4 caught only zero-inbound)|
|G3_sink_page|warn|reachable non-entry page with zero live internal outbound links|
|G4_single_source_page|warn|in-degree exactly 1 — one deletion orphans the page|
|G5_deep_page|warn|BFS click depth > `--max-depth` (default 3)|

Census (never findings): `root_escape_census` (W247 owns the escape law),
`deploy_dependent_dir_links` (dir/README links resolve on GitHub Pages, 404 on
plain static hosts), `ref_forms` per attr:class.

Exit codes: 0 clean (warns allowed) · 1 G1/G2 errors, or warns under `--strict` · 2 usage/IO.
Flags: `--site-root --entry --json --out --strict --max-depth`. Determinism verified byte-equal.

## Live site run (`site/`, entry `index.html`)

rc=1 · 147 pages · 1258 live edges · 5 components · reachable 135 · depth hist {0:1, 1:111, 2:21, 3:2}

- **G1 = 0 / deploy_dependent = 8**: architecture-map.html's 8 `oss-tools/<tool>/` dir links all
  resolve via directory README.md on GitHub Pages. The naive "no `oss-tools/tool/index.html` file
  ⇒ 8 dead targets" reading is a FALSE POSITIVE; W247 `check_link_anchor_graph.py` also misses
  these (its BFS skips non-`.html` suffix hits entirely). Fixed as census-not-finding.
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
2. Dir links (`href="tool/"`) were neither resolved to `index.html` nor flagged; a
   dir-without-index-with-README is deploy-dependent, dir-with-neither is G1.

## Owner-gated (site changes; this wave is tooling only)

- 12 G2 orphans: link from a hub page or cut (W247 orphan pool decision still open).
- 8 oss-tools dir links: keep as-is (Pages renders READMEs) or add explicit index.html.
- 2 G3 sinks, 11 G4 single-source: navigation wiring choices.

## Verification

- `pytest scripts/test_portfolio_link_graph_cli.py -q` → 26 passed in 0.31s
- `ruff check --select F,E9` → clean
- Live rc=1; JSON byte-deterministic across two runs; text mode + `--strict` + rc2 bad-root exercised.
