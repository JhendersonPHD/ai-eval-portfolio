# SVG path-complexity + redundant-transform audit

schema `l3-portfolio/svg-path-complexity/v1` v1.0.0

- files: 484 | svg roots: 438 | paths: 3063 (with d: 3063)
- commands total: 12682 | max per path: 54 (max 800, warn 250)
- transform elements: 2657 | identity: 1533 | unparsed: 0
- routed viewBox-missing roots (W103/W128/W213/W309): 9
- errors: 1533 | advisories: 0

## Interpretation (measured, not assumed)

- **Zero P1/P2 at the shipped defaults.** The heaviest single path in the repo is **54 commands** (`tools/inline_svg_budget_examples/defective.html`); the default error budget is 800. Sensitivity sweep on this corpus: `--max-commands 40` -> 18 paths, 25 -> 22, 10 -> 75. The default is an export-blowup guard, so a budget tuned to the shipped corpus is an owner decision (W319c), not a constant this tool may invent.
- **All 1533 T1 hits are one shape: `rotate(-0 x y)`** — matplotlib's rotated-tick-label path, where a negative-zero angle makes the rotation a mathematical no-op while still pushing a coordinate system. 0 empty-attribute hits, 0 unparsed. Concentration: `chart_jepa_vs_recon.svg` x100 (and its byte-identical `site/media/charts/` copy), `chart_ttc_scaling.svg` x91, `mutation_kill_map_heatmap.svg` x83 (x2), `ttc_pareto_frontier.svg` x40+, across 34 documents.
- **Parent tree is clean on T1**: `--root .. --exclude 'ai-eval-portfolio/*'` (349 files, 8837 transform elements) yields **0 identity transforms** and 12 A3 `dead_path` advisories — the residue is specific to the ai-eval-portfolio chart population.
- **viewBox was deliberately not re-judged**: 9 unviewBoxed roots here are routed census (W103 V1 / W128 / W213 / W309 G2 own that error); P2 uses it only as the join condition, and P2 never fired — no unviewBoxed root carries a heavy path.

## Grounding (fetched live 2026-12-28 via ops/research/search_hub.py)

- <https://svgo.dev/docs/plugins/convertTransform/> — `removeUseless` is an on-by-default svgo behaviour: the ecosystem treats a useless transform as removable, which is why a gate must NAME the residue before an optimiser silently rewrites assets out from under a diff.
- <https://developer.mozilla.org/en-US/docs/Web/SVG/Reference/Attribute/transform> — the attribute applies to the element AND its children, and as a presentation attribute it loses to the CSS `transform` property; a no-op still forces a coordinate-system push, and CSS-supplied transforms are out of this gate's reach by construction.
- <https://www.svggenie.com/blog/remove-invisible-elements-from-svg> (2026-09-29) — invisible does not mean unused; the reason A3 `dead_path` stays an advisory rather than an error.

## Findings (first 60 rows; all 1534 in the JSON beside this file)

| file | line | law | rule | detail |
|---|---|---|---|---|
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 94 | T1 | redundant_transform | identity transform 'rotate(-0 87.710209 290.078273)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 104 | T1 | redundant_transform | identity transform 'rotate(-0 164.29569 290.078273)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 114 | T1 | redundant_transform | identity transform 'rotate(-0 240.881172 290.077492)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 124 | T1 | redundant_transform | identity transform 'rotate(-0 317.466653 290.078273)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 134 | T1 | redundant_transform | identity transform 'rotate(-0 394.052135 290.077492)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 156 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 279.278664)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 171 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 244.929338)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 186 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 210.580012)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 201 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 176.230686)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 216 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 141.88136)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 231 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 107.532034)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 259 | T1 | redundant_transform | identity transform 'rotate(-0 87.710209 96.538815)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 262 | T1 | redundant_transform | identity transform 'rotate(-0 164.29569 96.538815)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 265 | T1 | redundant_transform | identity transform 'rotate(-0 240.881172 96.538815)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 268 | T1 | redundant_transform | identity transform 'rotate(-0 317.466653 268.285445)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 271 | T1 | redundant_transform | identity transform 'rotate(-0 394.052135 268.285445)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 274 | T1 | redundant_transform | identity transform 'rotate(-0 240.881172 66.818813)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 379 | T1 | redundant_transform | identity transform 'rotate(-0 827.852135 290.078273)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 396 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 279.278664)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 411 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 246.591402)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 426 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 213.90414)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 441 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 181.216879)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 456 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 148.529617)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 471 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 115.842355)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 486 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 83.155093)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 534 | T1 | redundant_transform | identity transform 'rotate(-0 674.681172 66.818813)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 637 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 551.750234)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 652 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 527.907761)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 667 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 504.065288)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 682 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 480.222814)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 697 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 456.380341)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 712 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 432.537868)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 727 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 408.695394)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 742 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 384.852921)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 757 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 361.010448)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 785 | T1 | redundant_transform | identity transform 'rotate(-0 93.914061 380.998973)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 788 | T1 | redundant_transform | identity transform 'rotate(-0 191.892135 513.457159)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 791 | T1 | redundant_transform | identity transform 'rotate(-0 289.870209 513.457159)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 794 | T1 | redundant_transform | identity transform 'rotate(-0 387.848283 513.457159)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 797 | T1 | redundant_transform | identity transform 'rotate(-0 240.881172 339.290383)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 881 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 551.750234)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 896 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 523.309616)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 911 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 494.868997)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 926 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 466.428378)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 941 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 437.987759)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 956 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 409.547141)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 971 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 381.106522)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 986 | T1 | redundant_transform | identity transform 'rotate(-0 474.762344 352.665903)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 1014 | T1 | redundant_transform | identity transform 'rotate(-0 534.37657 497.560362)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 1017 | T1 | redundant_transform | identity transform 'rotate(-0 674.681172 466.872935)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 1020 | T1 | redundant_transform | identity transform 'rotate(-0 814.985774 383.598803)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 1042 | T1 | redundant_transform | identity transform 'rotate(-0 674.681172 339.290383)' — a no-op still creates a coordinate-system boundary |
| runs/adversarial-guardrail-rag-eval/guardrail_rag_summary.svg | 1046 | T1 | redundant_transform | identity transform 'rotate(-0 439.2 20.926125)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 59 | T1 | redundant_transform | identity transform 'rotate(-0 66.85059 318.075312)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 74 | T1 | redundant_transform | identity transform 'rotate(-0 137.224085 318.075312)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 89 | T1 | redundant_transform | identity transform 'rotate(-0 207.59758 318.075312)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 104 | T1 | redundant_transform | identity transform 'rotate(-0 277.971075 318.075312)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 119 | T1 | redundant_transform | identity transform 'rotate(-0 348.34457 318.075312)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 123 | T1 | redundant_transform | identity transform 'rotate(-0 227.865146 332.076094)' — a no-op still creates a coordinate-system boundary |
| runs/citation-entailment-pareto/citation_pareto_chart.svg | 144 | T1 | redundant_transform | identity transform 'rotate(-0 40.962344 295.662045)' — a no-op still creates a coordinate-system boundary |

_+1474 more rows — see `W319-SVG-PATH-COMPLEXITY-2026-12-28.json`_
