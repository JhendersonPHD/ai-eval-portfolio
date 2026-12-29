# Markdown link-surface audit — 2026-12-28 (Wave 480)

- tool: `scripts/md_link_surface_cli.py` (schema `l3-portfolio/md-link-surface/v1`, stdlib-only, read-only)
- full machine output: `reports/md-link-surface-2026-12-28.json` (6,405 findings, all rows)
- invocation: `/usr/bin/python3 scripts/md_link_surface_cli.py --root . --json` ; publish root auto-detected from `.github/workflows` `upload-pages-artifact` path → `site/`
- determinism: two consecutive runs byte-identical (`cmp` clean)
- exit code: 2 (SEVERE present)

## Corpus

|measure|value|
|---|---|
|Markdown files scanned|560|
|link constructs parsed|2,706|
|nested/escaped-bracket link surfaces (M1 class)|40|
|directory destinations|77|
|bare URLs (M3)|6,315|
|reference definitions (after GFM footnote exclusion)|11|
|SEVERE|14|
|ADVISORY|6,391|

## Findings by code

|code|name|severity split|count|
|---|---|---|---|
|M1|nested_bracket_link_surface|40 ADVISORY|40|
|M2|empty_link_text|0|0|
|M3|bare_url_unlinked|6,315 ADVISORY|6,315|
|M4|directory_target_unservable|8 SEVERE / 36 ADVISORY|44|
|M5|reference_definition_unresolvable|6 SEVERE (planted fixtures only)|6|

## The blind spot this tool exists to close (proof)

All 40 M1 surfaces are badge-wrapped links shaped `[![alt](badge.svg)](TARGET)`.
The incumbent auditors parse the line, but their regexes stop at the first `]`,
so the destination they record is the **badge URL**, never the real target:

```
site/oss-tools/agent-zombie-trace/README.md:5
  real target (this tool): LICENSE
  W255 docs_link_heading_audit.py associates: https://img.shields.io/badge/license-MIT-10b981.svg
  W468 port_anchor_slug_cli   associates: https://img.shields.io/badge/license-MIT-10b981.svg
```

Measured: **40 / 40** M1 findings have a destination that never appears in
either incumbent's per-line destination list. W255 classifies them as external
(skips file existence); W468 S1 skips externals too. A broken
`[![ci](badge)](gone.md)` therefore passes both auditors silently. All 40
currently resolve (ADVISORY = coverage debt: no tool has ever checked them);
the law escalates the same construct to SEVERE the moment a target goes missing.

## SEVERE detail (14)

**M4 × 8** — `site/oss-tools/*/README.md:7` links `[tests](tests/)` for
agent-zombie-trace, cua-ruler-bench, h3-video-eval, jepa-occlusion-probe,
judge-drift-check, kv-slo-bench, mcp-firewall-scan, rag-injection-fuzz.
`tests/` exists in the repo, so `os.path.exists()` checks (W255 L1, W282, W247)
pass, but the directory is not copied into the Pages publish root and holds no
index page: visitors clicking "tests" on the published portfolio get a 404.
Fix = link a real page or the GitHub tree URL — owner-gated content edit.

**M5 × 6** — all six sit in intentional-defect fixtures
(`fixtures/md-footnote-lint/doc-a-all-kinds.md`, `fixtures/md-link-dup/*`):
the tool catches the planted bugs the fixtures were built to contain. Zero M5
in real site/docs content after the footnote fix below.

## ADVISORY volume

**M3 × 6,315** — dominated by generated machine reports under `runs/` (4,962
rows in `runs/link-rel/link_rel_report.md`) plus past audit dumps in `reports/`.
Recommend CI `--exclude runs/` for M3 rather than hand-fixing generated
artifacts. **M4 × 36** — repo-internal directory links outside the publish root
(e.g. `README.md:55` → `runs/calibration-reliability/`): GitHub renders a
directory tree, a static host would 404.

## Dogfood-caught false positive (fixed in-wave)

First run flagged 16 M5 SEVERE, 3 of them in real docs:
`tools/check_md_citation_links_example.md` `[^telemetry]: VexPivot telemetry
shows…` — a **GFM footnote definition** (renders as a footnote on GitHub) was
parsed as a link reference definition with destination `VexPivot`. Fix: GFM 0.29
reserves footnote labels (`^` + word chars, no whitespace) and footnote
definitions take priority over link reference definitions, so
`reference_definitions()` now skips matching lines. Regression tests:
`test_m5_gfm_footnote_definition_is_not_a_link_definition`,
`test_m5_footnote_like_label_with_space_falls_back_to_link_def` (label `^ ghost`
cannot be a footnote → stays a link def). The other 10 first-run M5 rows were
footnote-shaped fixture prose; fixture M5 coverage stays intact via
`fixtures/md-link-dup/` (4 dest-missing rows) and 12 dedicated unit tests.

## Laws

|code|law|severity rule|
|---|---|---|
|M1|link text carries nested/escaped brackets → invisible to the two regex incumbents|SEVERE if destination missing/escapes root; ADVISORY (coverage debt) if it resolves|
|M2|inline link with empty visible text but a destination|SEVERE (WCAG 2.4.4 / 4.1.2); images exempt|
|M3|bare URL outside any link construct|ADVISORY (GFM autolink-only; anchor text is the raw URL)|
|M4|destination resolves to a directory with no servable page inside|SEVERE under the Pages publish root (hard 404), ADVISORY elsewhere (GitHub shows a tree)|
|M5|winning reference-definition destination (file class) missing / escapes root; GFM footnote definitions excluded per 0.29 priority|SEVERE, reported at the definition line with `used_at`|

Anchors (`#frag`) are W348's contract; same-doc/cross-doc heading checks are
W468/W348's; M1–M5 cover the file-link surface + link-HTML validity they miss.

## Verification

- offline suite: **105 passed, 0 failed** in 0.39s (`/usr/bin/python3 -m pytest --noconftest -q -p no:cacheprovider scripts/test_md_link_surface_cli.py`)
- negative controls: real-repo shapes (`README.md:55` directory link → M4 SEVERE under publish root; badge→missing-file → M1 SEVERE) both fire
- masking: fenced/tilde code, indented code after non-paragraph, HTML comments, inline code spans suppress findings; backslash-escape-before-code-span order follows CommonMark 0.31.2
- rc contract: 0 clean, 1 usage/missing path, 2 findings (strict: any; else SEVERE only)
- self-found bug during dogfood: infinite loop in `reference_definitions` (the footnote-fix edit dropped the non-definition `i += 1`) caught by three hangs at "8 tests"; fixed same wave, suite re-green, corpus run then completed in 9s
