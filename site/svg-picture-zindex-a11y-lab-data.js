// svg-picture-zindex-a11y-lab-data.js -- PF-45 / W95-2 live offline audit dataset.
// Sources: 5 l3-portfolio/scripts/ CLIs (W168, W169, W315-W317), 8 scripts/ builders,
// and reports/alt-text-quality.json captured live 2026-12-25 across 128 site/ HTML pages.
// Zero external URLs, zero host-home paths, zero block comments, 100% baseline parity.
window.SVG_PICTURE_ZINDEX_DATA = {
  "schema": "l3-portfolio/svg-picture-zindex-a11y-lab-data/v1",
  "feature_id": "PF-45",
  "wave": "W95-2",
  "generated_date": "2026-12-25",
  "pii_paths": 0,
  "n_l3_scripts": 5,
  "n_repo_scripts": 8,
  "n_scripts": 13,
  "l3_scripts_lines": 3249,
  "l3_scripts_bytes": 144612,
  "repo_scripts_lines": 2828,
  "repo_scripts_bytes": 117716,
  "scripts_lines_total": 6077,
  "scripts_bytes_total": 262328,
  "alt_text_report_bytes": 25062,
  "coverage_baseline": {
    "l3_scripts_min_floor": 86,
    "l3_scripts_live_non_test": 88,
    "repo_scripts_min_floor": 190,
    "repo_scripts_live_non_test": 190,
    "reports_json_min_floor": 138,
    "reports_json_live": 138,
    "baseline_pct": 100
  },
  "census_note": {
    "captured_date": "2026-12-25",
    "site_html_total": 128,
    "site_html_root": 120,
    "site_html_subtree": 8,
    "includes_untracked_fragment": "site/page.html",
    "dogfood_zindex_ceiling": 900
  },
  "svg_desc_alt": {
    "w168_files_scanned": 128,
    "w168_files_with_svg": 34,
    "w168_svgs_seen": 200,
    "w168_svgs_decorative": 134,
    "w168_svgs_with_title": 5,
    "w168_svgs_with_desc": 1,
    "w168_errors": 0,
    "w168_advisories": 41,
    "w168_law_counts": {
      "A1": 1,
      "A4": 40
    },
    "w168_top_pages": [
      {
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "a4": 3,
        "a1": 0
      },
      {
        "page": "cua-ruler-bench-walkthrough.html",
        "a4": 3,
        "a1": 0
      },
      {
        "page": "h3-video-eval-walkthrough.html",
        "a4": 3,
        "a1": 0
      },
      {
        "page": "index.html",
        "a4": 3,
        "a1": 0
      },
      {
        "page": "architecture.html",
        "a4": 2,
        "a1": 0
      },
      {
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "a4": 2,
        "a1": 0
      },
      {
        "page": "recruiter-pack.html",
        "a4": 2,
        "a1": 0
      },
      {
        "page": "agent-zombie-trace-walkthrough.html",
        "a4": 1,
        "a1": 0
      },
      {
        "page": "architecture-map.html",
        "a4": 1,
        "a1": 0
      },
      {
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "a4": 1,
        "a1": 0
      }
    ],
    "w168_laws": [
      {
        "code": "E1",
        "name": "describedby_dangling_target",
        "severity": "error",
        "hits": 0,
        "rule": "aria-describedby token matches no id in page; overrides child <desc>."
      },
      {
        "code": "E2",
        "name": "describedby_targets_all_empty",
        "severity": "error",
        "hits": 0,
        "rule": "Every aria-describedby target resolves to an element with empty text."
      },
      {
        "code": "A1",
        "name": "desc_unreferenced_no_id",
        "severity": "advisory",
        "hits": 1,
        "rule": "Live non-empty <desc> with no id; cannot be wired via aria-describedby."
      },
      {
        "code": "A2",
        "name": "desc_id_never_referenced",
        "severity": "advisory",
        "hits": 0,
        "rule": "<desc id=X> whose id appears in no aria-describedby token on page."
      },
      {
        "code": "A3",
        "name": "describedby_self_reference",
        "severity": "advisory",
        "hits": 0,
        "rule": "aria-describedby resolves to the <svg>'s own id instead of child <desc>."
      },
      {
        "code": "A4",
        "name": "complex_graphic_undescribed",
        "severity": "advisory",
        "hits": 40,
        "rule": "Named graphic (>=6 primitives) with no reachable description channel."
      },
      {
        "code": "A5",
        "name": "decorative_but_described",
        "severity": "advisory",
        "hits": 0,
        "rule": "Decorative svg (aria-hidden/presentation) carrying resolving aria-describedby."
      }
    ],
    "alt_pages_audited": 60,
    "alt_images_audited": 39,
    "alt_decorative": 1,
    "alt_non_decorative": 38,
    "alt_finding_count": 31,
    "alt_by_law": {
      "D1": 1,
      "M1": 4,
      "M2": 12,
      "Q3": 14
    },
    "alt_budgets": {
      "min_alt_chars": 15,
      "max_alt_chars": 125,
      "dim_tolerance": 2,
      "upscale_factor": 1.5
    },
    "alt_laws": [
      {
        "code": "Q3",
        "name": "alt_over_125_chars",
        "severity": "advisory",
        "hits": 14,
        "rule": "Non-decorative <img> alt exceeds 125-char verbosity ceiling."
      },
      {
        "code": "M2",
        "name": "declared_intrinsic_dim_mismatch",
        "severity": "advisory",
        "hits": 12,
        "rule": "Declared width/height differs from intrinsic SVG/PNG dimensions (>2px)."
      },
      {
        "code": "M1",
        "name": "missing_width_height_reserve",
        "severity": "advisory",
        "hits": 4,
        "rule": "<img> lacks width/height and inline aspect-ratio layout reserve."
      },
      {
        "code": "D1",
        "name": "undeclared_decorative_alt",
        "severity": "advisory",
        "hits": 1,
        "rule": "alt=\"\" without explicit role=\"presentation|none\" or aria-hidden=\"true\"."
      }
    ],
    "q3_items": [
      {
        "page": "adversarial-guardrail-rag-eval.html",
        "element": "img[0] src=media/charts/adversarial-guardrail-rag-eval/guardrail_rag_summary.png",
        "chars": 288,
        "detail": "alt is 288 chars > 125: 'Four-panel chart showing CS 35 offline guardrail P/R/F1/FPR/bypass-ASR metrics, '\u2026"
      },
      {
        "page": "coding-rl-verifiable-rewards-eval.html",
        "element": "img[0] src=media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.png",
        "chars": 261,
        "detail": "alt is 261 chars > 125: 'Chart comparing reward-hacking pass rate and discrimination (ROC-AUC, F1) across'\u2026"
      },
      {
        "page": "test-time-compute-verifier-eval.html",
        "element": "img[0] src=media/charts/test-time-compute-eval/chart_ttc_scaling.png",
        "chars": 244,
        "detail": "alt is 244 chars > 125: '4-panel benchmark chart comparing pass@1, majority-vote self-consistency, oracle'\u2026"
      },
      {
        "page": "citation-entailment-pareto.html",
        "element": "img[0] src=media/charts/citation-entailment-pareto/citation_pareto_chart.png",
        "chars": 223,
        "detail": "alt is 223 chars > 125: 'Pareto scatter of graded accuracy versus assumed latency with bubble sizes propo'\u2026"
      },
      {
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "element": "img[0] src=media/charts/guardrail-injection-precision-recall/roc_pr_chart.png",
        "chars": 210,
        "detail": "alt is 210 chars > 125: 'ROC and precision-recall curves for the lexical regex, weighted feature and chan'\u2026"
      },
      {
        "page": "test-time-compute-memory-eval.html",
        "element": "img[2] src=media/charts/test-time-compute-memory-eval/charts/context_rot_and_tool",
        "chars": 208,
        "detail": "alt is 208 chars > 125: 'Experiment B context-rot exact match across 2k to 32k tokens comparing raw full '\u2026"
      },
      {
        "page": "jepa-world-model-latent-prediction-eval.html",
        "element": "img[0] src=media/charts/jepa-world-model-eval/chart_jepa_vs_recon.png",
        "chars": 194,
        "detail": "alt is 194 chars > 125: '4-panel benchmark chart comparing JEPA variants and pixel reconstruction across '\u2026"
      },
      {
        "page": "coding-rl-verifiable-rewards-eval.html",
        "element": "img[1] src=media/charts/coding-rl-eval/charts/mutation_kill_map_heatmap.png",
        "chars": 192,
        "detail": "alt is 192 chars > 125: 'Heatmap of mutation kill rates by task and AST operator class for weak public te'\u2026"
      },
      {
        "page": "test-time-compute-memory-eval.html",
        "element": "img[0] src=media/charts/test-time-compute-memory-eval/charts/ttc_pareto_frontier.",
        "chars": 180,
        "detail": "alt is 180 chars > 125: 'Experiment A TTC accuracy versus mean total tokens Pareto frontier comparing gre'\u2026"
      },
      {
        "page": "test-time-compute-memory-eval.html",
        "element": "img[1] src=media/charts/test-time-compute-memory-eval/charts/ttc_domain_breakdown",
        "chars": 164,
        "detail": "alt is 164 chars > 125: 'Experiment A domain scaling breakdown across coding, math, and reasoning plus st'\u2026"
      },
      {
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "element": "img[5] src=media/charts/jepa-real-weights-eval/jepa_occlusion_rankme_anisotropy.p",
        "chars": 146,
        "detail": "alt is 146 chars > 125: 'RankME anisotropy and top-1 instance retrieval under occlusion across four Works'\u2026"
      },
      {
        "page": "pass-at-k-confidence-bands.html",
        "element": "img[0] src=media/charts/pass-at-k-confidence/pass_at_k_confidence.svg",
        "chars": 144,
        "detail": "alt is 144 chars > 125: 'Mean pass@k curve from k=1 to k=20 with a 95% confidence band, rising from 58.3%'\u2026"
      },
      {
        "page": "test-time-compute-verifier-eval.html",
        "element": "img[1] src=media/charts/test-time-compute-eval/chart_verifier_economics.png",
        "chars": 136,
        "detail": "alt is 136 chars > 125: '2-panel benchmark chart showing the iso-compute accuracy frontier across equal c'\u2026"
      },
      {
        "page": "jepa-world-model-latent-prediction-eval.html",
        "element": "img[1] src=media/charts/jepa-world-model-eval/chart_occlusion_and_flops.png",
        "chars": 133,
        "detail": "alt is 133 chars > 125: '2-panel benchmark chart showing linear-probe accuracy under spatial block occlus'\u2026"
      }
    ],
    "findings": [
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A1",
        "page": "eval-reproduction-guide.html",
        "metric": "line 88 (175c <desc>)",
        "chars": 175,
        "severity": "advisory",
        "detail": "<desc> with text (175 chars) has no id, so no aria-describedby can ever reference it; AT support for a bare <desc> is unreliable"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "agent-zombie-trace-walkthrough.html",
        "metric": "line 183 (9 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 9 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "architecture-map.html",
        "metric": "line 255 (52 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 52 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "architecture.html",
        "metric": "line 10 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "case-studies/qwen4-3toad-mtp-cache-agent914.html",
        "metric": "line 100 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "case-studies/rdna4-moe-speculative-inference-failover.html",
        "metric": "line 155 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        "metric": "line 86 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "case-studies/streaming-voice-vision-taint-a11y-verification.html",
        "metric": "line 176 (6 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 6 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "case-studies/unified-kv-vulkan-inference-recovery.html",
        "metric": "line 165 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "case-studies/zero-flicker-viseme-motion-graph-avatar.html",
        "metric": "line 172 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "coordinate-ruler-perceptual-gate.html",
        "metric": "line 120 (8 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 8 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "cua-ruler-bench-walkthrough.html",
        "metric": "line 126 (11 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 11 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "W168 svg_aria_title_desc_parity_cli",
        "category": "w168_svg",
        "law": "A4",
        "page": "decoy-roster-identity-gate.html",
        "metric": "line 89 (11 prims)",
        "chars": null,
        "severity": "advisory",
        "detail": "complex graphic: 11 shape primitives with an attempted name and no reachable description channel (no wired live <desc>, no aria-describedby token resolving to text) \u2014 WCAG 1.1.1 long-description case"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "adversarial-guardrail-rag-eval.html",
        "metric": "288 chars",
        "chars": 288,
        "severity": "advisory",
        "detail": "alt is 288 chars > 125: 'Four-panel chart showing CS 35 offline guardrail P/R/F1/FPR/bypass-ASR metrics, '\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "metric": "210 chars",
        "chars": 210,
        "severity": "advisory",
        "detail": "alt is 210 chars > 125: 'ROC and precision-recall curves for the lexical regex, weighted feature and chan'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "citation-entailment-pareto.html",
        "metric": "223 chars",
        "chars": 223,
        "severity": "advisory",
        "detail": "alt is 223 chars > 125: 'Pareto scatter of graded accuracy versus assumed latency with bubble sizes propo'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "metric": "261 chars",
        "chars": 261,
        "severity": "advisory",
        "detail": "alt is 261 chars > 125: 'Chart comparing reward-hacking pass rate and discrimination (ROC-AUC, F1) across'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "metric": "192 chars",
        "chars": 192,
        "severity": "advisory",
        "detail": "alt is 192 chars > 125: 'Heatmap of mutation kill rates by task and AST operator class for weak public te'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "deco_d1",
        "law": "D1",
        "page": "index.html",
        "metric": "alt=\"\" undeclared",
        "chars": null,
        "severity": "advisory",
        "detail": "alt=\"\" without role=presentation|none or aria-hidden=true \u2014 decorative intent is legal but undeclared"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 936x374 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 878x590 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 835x345 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 975x428 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 1074x591 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 864x590 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 576x360 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 648x360 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 943x386 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 943x386 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 518x302 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M2",
        "page": "index.html",
        "metric": "760x440 mismatch",
        "chars": null,
        "severity": "advisory",
        "detail": "declared 760x440 != intrinsic 792x331 (tolerance 2px)"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M1",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "metric": "no width/height",
        "chars": null,
        "severity": "advisory",
        "detail": "width=None height=None and no inline aspect-ratio reserve"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M1",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "metric": "no width/height",
        "chars": null,
        "severity": "advisory",
        "detail": "width=None height=None and no inline aspect-ratio reserve"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M1",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "metric": "no width/height",
        "chars": null,
        "severity": "advisory",
        "detail": "width=None height=None and no inline aspect-ratio reserve"
      },
      {
        "source": "alt-text-quality.json",
        "category": "dim_m1_m2",
        "law": "M1",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "metric": "no width/height",
        "chars": null,
        "severity": "advisory",
        "detail": "width=None height=None and no inline aspect-ratio reserve"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "metric": "146 chars",
        "chars": 146,
        "severity": "advisory",
        "detail": "alt is 146 chars > 125: 'RankME anisotropy and top-1 instance retrieval under occlusion across four Works'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "metric": "194 chars",
        "chars": 194,
        "severity": "advisory",
        "detail": "alt is 194 chars > 125: '4-panel benchmark chart comparing JEPA variants and pixel reconstruction across '\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "metric": "133 chars",
        "chars": 133,
        "severity": "advisory",
        "detail": "alt is 133 chars > 125: '2-panel benchmark chart showing linear-probe accuracy under spatial block occlus'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "pass-at-k-confidence-bands.html",
        "metric": "144 chars",
        "chars": 144,
        "severity": "advisory",
        "detail": "alt is 144 chars > 125: 'Mean pass@k curve from k=1 to k=20 with a 95% confidence band, rising from 58.3%'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "test-time-compute-memory-eval.html",
        "metric": "180 chars",
        "chars": 180,
        "severity": "advisory",
        "detail": "alt is 180 chars > 125: 'Experiment A TTC accuracy versus mean total tokens Pareto frontier comparing gre'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "test-time-compute-memory-eval.html",
        "metric": "164 chars",
        "chars": 164,
        "severity": "advisory",
        "detail": "alt is 164 chars > 125: 'Experiment A domain scaling breakdown across coding, math, and reasoning plus st'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "test-time-compute-memory-eval.html",
        "metric": "208 chars",
        "chars": 208,
        "severity": "advisory",
        "detail": "alt is 208 chars > 125: 'Experiment B context-rot exact match across 2k to 32k tokens comparing raw full '\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "test-time-compute-verifier-eval.html",
        "metric": "244 chars",
        "chars": 244,
        "severity": "advisory",
        "detail": "alt is 244 chars > 125: '4-panel benchmark chart comparing pass@1, majority-vote self-consistency, oracle'\u2026"
      },
      {
        "source": "alt-text-quality.json",
        "category": "alt_q3",
        "law": "Q3",
        "page": "test-time-compute-verifier-eval.html",
        "metric": "136 chars",
        "chars": 136,
        "severity": "advisory",
        "detail": "alt is 136 chars > 125: '2-panel benchmark chart showing the iso-compute accuracy frontier across equal c'\u2026"
      }
    ]
  },
  "picture_decoding": {
    "w169_html_files": 128,
    "w169_pictures_total": 0,
    "w169_errors": 0,
    "w169_advisories": 0,
    "w169_verdict": "PASS",
    "w169_scenarios": [
      {
        "kind": "w169_law",
        "code": "O1_unconditional_blocker",
        "severity": "error",
        "hits": 0,
        "chain": "untyped(srcset) -> image/avif -> image/webp",
        "rank_flow": "blocker -> 0 -> 1",
        "detail": "Untyped unconditional source ahead of another branch matches every UA and smothers all later rungs."
      },
      {
        "kind": "w169_law",
        "code": "O2_legacy_before_modern",
        "severity": "error",
        "hits": 0,
        "chain": "image/jpeg -> image/avif -> image/webp",
        "rank_flow": "2 -> 0 -> 1",
        "detail": "Universal raster listed before modern AVIF/WebP in same media bucket; every UA ships the heavier legacy file."
      },
      {
        "kind": "w169_law",
        "code": "O3_modern_ladder_inverted",
        "severity": "advisory",
        "hits": 0,
        "chain": "image/webp -> image/avif -> image/jpeg",
        "rank_flow": "1 -> 0 -> 2",
        "detail": "WebP listed before AVIF in same bucket; AVIF-capable UAs also decode WebP so AVIF never fires."
      },
      {
        "kind": "w169_law",
        "code": "O4_duplicate_type_declaration",
        "severity": "advisory",
        "hits": 0,
        "chain": "image/avif -> image/avif -> image/webp",
        "rank_flow": "0 -> 0 -> 1",
        "detail": "Two sources in one media bucket declare the same effective MIME type; second adds zero format coverage."
      }
    ],
    "w316_pages": 128,
    "w316_imgs": 109,
    "w316_sources": 55,
    "w316_inputs": 357,
    "w316_decoding": {
      "absent": 2,
      "async": 101,
      "auto": 0,
      "boolean": 0,
      "empty": 0,
      "invalid": 0,
      "sync": 6
    },
    "w316_lazy": 94,
    "w316_first_rendered": 15,
    "w316_gate_errors": 0,
    "w316_advisories": 1,
    "w316_counts": {
      "N1": 0,
      "N2": 0,
      "N3": 1,
      "N4": 0,
      "N5": 0
    },
    "w316_laws": [
      {
        "code": "N1",
        "name": "decoding_unsupported_element",
        "severity": "error",
        "hits": 0,
        "rule": "decoding attribute on <source> or <input> (valid on <img> only; parsed and ignored)."
      },
      {
        "code": "N2",
        "name": "lazy_sync_contradiction",
        "severity": "advisory",
        "hits": 0,
        "rule": "<img> carries loading=\"lazy\" AND decoding=\"sync\" (defers fetch then blocks scroll paint)."
      },
      {
        "code": "N3",
        "name": "lcp_candidate_sync_decode",
        "severity": "advisory",
        "hits": 1,
        "rule": "First rendered <img> carries decoding=\"sync\", holding LCP presentation step (videos.html:83)."
      },
      {
        "code": "N4",
        "name": "hint_on_unrendered_img",
        "severity": "advisory",
        "hits": 0,
        "rule": "decoding hint on hidden or inline display:none <img> with no presentation step."
      },
      {
        "code": "N5",
        "name": "sync_decode_unreserved_box",
        "severity": "advisory",
        "hits": 0,
        "rule": "decoding=\"sync\" with missing positive width/height and no inline aspect-ratio."
      }
    ],
    "w316_pages_list": [
      {
        "kind": "w316_page",
        "page": "videos.html",
        "imgs": 48,
        "async": 41,
        "sync": 6,
        "absent": 1,
        "lazy": 41,
        "async_pct": 85.4,
        "hero": "sync",
        "status": "N3 LCP sync (line 83)"
      },
      {
        "kind": "w316_page",
        "page": "h3-social-gallery.html",
        "imgs": 13,
        "async": 13,
        "sync": 0,
        "absent": 0,
        "lazy": 13,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "index.html",
        "imgs": 13,
        "async": 13,
        "sync": 0,
        "absent": 0,
        "lazy": 11,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "architecture-map.html",
        "imgs": 9,
        "async": 9,
        "sync": 0,
        "absent": 0,
        "lazy": 9,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "jepa-vs-llm-eval-translation-matrix.html",
        "imgs": 6,
        "async": 5,
        "sync": 0,
        "absent": 1,
        "lazy": 2,
        "async_pct": 83.3,
        "hero": "absent",
        "status": "1 absent decoding"
      },
      {
        "kind": "w316_page",
        "page": "live-3toad-moe-kv-slo.html",
        "imgs": 4,
        "async": 4,
        "sync": 0,
        "absent": 0,
        "lazy": 4,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "otel-genai-trace-silent-zombie.html",
        "imgs": 3,
        "async": 3,
        "sync": 0,
        "absent": 0,
        "lazy": 2,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "test-time-compute-memory-eval.html",
        "imgs": 3,
        "async": 3,
        "sync": 0,
        "absent": 0,
        "lazy": 3,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "coding-rl-verifiable-rewards-eval.html",
        "imgs": 2,
        "async": 2,
        "sync": 0,
        "absent": 0,
        "lazy": 2,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "jepa-world-model-latent-prediction-eval.html",
        "imgs": 2,
        "async": 2,
        "sync": 0,
        "absent": 0,
        "lazy": 2,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "test-time-compute-verifier-eval.html",
        "imgs": 2,
        "async": 2,
        "sync": 0,
        "absent": 0,
        "lazy": 2,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "adversarial-guardrail-rag-eval.html",
        "imgs": 1,
        "async": 1,
        "sync": 0,
        "absent": 0,
        "lazy": 0,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "imgs": 1,
        "async": 1,
        "sync": 0,
        "absent": 0,
        "lazy": 1,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "citation-entailment-pareto.html",
        "imgs": 1,
        "async": 1,
        "sync": 0,
        "absent": 0,
        "lazy": 1,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      },
      {
        "kind": "w316_page",
        "page": "pass-at-k-confidence-bands.html",
        "imgs": 1,
        "async": 1,
        "sync": 0,
        "absent": 0,
        "lazy": 1,
        "async_pct": 100.0,
        "hero": "async",
        "status": "clean"
      }
    ]
  },
  "button_zindex": {
    "w315_pages": 128,
    "w315_controls": 2597,
    "w315_buttons": 2240,
    "w315_inputs": 357,
    "w315_gate_errors": 0,
    "w315_advisories": 0,
    "w315_input_types": [
      {
        "type": "range",
        "count": 188
      },
      {
        "type": "search",
        "count": 70
      },
      {
        "type": "checkbox",
        "count": 38
      },
      {
        "type": "radio",
        "count": 37
      },
      {
        "type": "number",
        "count": 16
      },
      {
        "type": "text",
        "count": 6
      },
      {
        "type": "date",
        "count": 1
      },
      {
        "type": "file",
        "count": 1
      }
    ],
    "w315_top_pages": [
      {
        "page": "videos.html",
        "controls": 153,
        "buttons": 152,
        "inputs": 1
      },
      {
        "page": "oss-tools-hub.html",
        "controls": 126,
        "buttons": 89,
        "inputs": 37
      },
      {
        "page": "index.html",
        "controls": 97,
        "buttons": 92,
        "inputs": 5
      },
      {
        "page": "playground.html",
        "controls": 74,
        "buttons": 62,
        "inputs": 12
      },
      {
        "page": "rag-fuzz-payload-matrix-explorer.html",
        "controls": 67,
        "buttons": 56,
        "inputs": 11
      },
      {
        "page": "grounding-overlay-lab.html",
        "controls": 64,
        "buttons": 60,
        "inputs": 4
      },
      {
        "page": "eval-reliability-lab.html",
        "controls": 56,
        "buttons": 53,
        "inputs": 3
      },
      {
        "page": "rag-grounding-lab.html",
        "controls": 56,
        "buttons": 48,
        "inputs": 8
      }
    ],
    "w317_pages": 128,
    "w317_css_files": 64,
    "w317_decls": 736,
    "w317_by_kind": {
      "file": 731,
      "inline": 0,
      "style-block": 5
    },
    "w317_gate_errors": 0,
    "w317_advisories": 225,
    "w317_counts": {
      "Z1": 80,
      "Z2": 144,
      "Z3": 1,
      "Z4": 0,
      "Z5": 0
    },
    "w317_ceiling_default": 1000,
    "w317_max_tiers_default": 8,
    "w317_sprawl_count": 4,
    "w317_values": [
      {
        "value": 2,
        "label": "2",
        "count": 270
      },
      {
        "value": 60,
        "label": "60",
        "count": 129
      },
      {
        "value": 1,
        "label": "1",
        "count": 68
      },
      {
        "value": 50,
        "label": "50",
        "count": 64
      },
      {
        "value": 999,
        "label": "999",
        "count": 64
      },
      {
        "value": 9990,
        "label": "9990",
        "count": 42
      },
      {
        "value": 1200,
        "label": "1200",
        "count": 38
      },
      {
        "value": 0,
        "label": "0",
        "count": 16
      },
      {
        "value": 3,
        "label": "3",
        "count": 8
      },
      {
        "value": 96,
        "label": "96",
        "count": 8
      },
      {
        "value": 75,
        "label": "75",
        "count": 6
      },
      {
        "value": 4,
        "label": "4",
        "count": 4
      },
      {
        "value": 80,
        "label": "80",
        "count": 4
      },
      {
        "value": 90,
        "label": "90",
        "count": 4
      },
      {
        "value": 95,
        "label": "95",
        "count": 4
      },
      {
        "value": 20,
        "label": "20",
        "count": 2
      },
      {
        "value": 40,
        "label": "40",
        "count": 2
      },
      {
        "value": 10,
        "label": "10",
        "count": 1
      },
      {
        "value": 900,
        "label": "900",
        "count": 1
      },
      {
        "value": 910,
        "label": "910",
        "count": 1
      }
    ],
    "laws": [
      {
        "auditor": "W315",
        "code": "T1",
        "name": "input_type_implicit",
        "severity": "advisory",
        "hits": 0
      },
      {
        "auditor": "W315",
        "code": "T2",
        "name": "input_type_invalid",
        "severity": "error",
        "hits": 0
      },
      {
        "auditor": "W315",
        "code": "T3",
        "name": "attr_type_mismatch",
        "severity": "error",
        "hits": 0
      },
      {
        "auditor": "W315",
        "code": "T4",
        "name": "modifier_non_submit",
        "severity": "error",
        "hits": 0
      },
      {
        "auditor": "W315",
        "code": "T5",
        "name": "modifier_no_owner",
        "severity": "error",
        "hits": 0
      },
      {
        "auditor": "W315",
        "code": "T6",
        "name": "type_duplicate",
        "severity": "advisory",
        "hits": 0
      },
      {
        "auditor": "W315",
        "code": "T7",
        "name": "form_attr_unresolved",
        "severity": "advisory",
        "hits": 0
      },
      {
        "auditor": "W317",
        "code": "Z1",
        "name": "magic_ceiling_escalation",
        "severity": "advisory",
        "hits": 80
      },
      {
        "auditor": "W317",
        "code": "Z2",
        "name": "duplicate_tier_per_page",
        "severity": "advisory",
        "hits": 144
      },
      {
        "auditor": "W317",
        "code": "Z3",
        "name": "static_no_effect",
        "severity": "advisory",
        "hits": 1
      },
      {
        "auditor": "W317",
        "code": "Z4",
        "name": "value_ignored",
        "severity": "error",
        "hits": 0
      },
      {
        "auditor": "W317",
        "code": "Z5",
        "name": "outside_rule_block",
        "severity": "error",
        "hits": 0
      }
    ],
    "ledger": [
      {
        "category": "sprawl",
        "axis": "W317 Layer Budget",
        "page": "index.html",
        "metric": "14 tiers | max 9990",
        "max_z": 9990,
        "tiers": 14,
        "decls": 27,
        "severity": "warn",
        "detail": "27 decls across 4 sources; tiers [0, 1, 2, 3, 4, 50, 60, 75, 80, 90, 95, 96, 999, 9990] (SPRAWL >8)"
      },
      {
        "category": "sprawl",
        "axis": "W317 Layer Budget",
        "page": "audit-sprint.html",
        "metric": "13 tiers | max 999",
        "max_z": 999,
        "tiers": 13,
        "decls": 26,
        "severity": "warn",
        "detail": "26 decls across 3 sources; tiers [0, 1, 2, 3, 4, 50, 60, 75, 80, 90, 95, 96, 999] (SPRAWL >8)"
      },
      {
        "category": "sprawl",
        "axis": "W317 Layer Budget",
        "page": "eval-drift-judge-bias-explorer.html",
        "metric": "13 tiers | max 999",
        "max_z": 999,
        "tiers": 13,
        "decls": 26,
        "severity": "warn",
        "detail": "26 decls across 3 sources; tiers [0, 1, 2, 3, 4, 50, 60, 75, 80, 90, 95, 96, 999] (SPRAWL >8)"
      },
      {
        "category": "sprawl",
        "axis": "W317 Layer Budget",
        "page": "tradeoff-calculator.html",
        "metric": "13 tiers | max 999",
        "max_z": 999,
        "tiers": 13,
        "decls": 26,
        "severity": "warn",
        "detail": "26 decls across 3 sources; tiers [0, 1, 2, 3, 4, 50, 60, 75, 80, 90, 95, 96, 999] (SPRAWL >8)"
      },
      {
        "category": "z1_ceiling",
        "axis": "W317 Layer Budget",
        "page": "audit.html",
        "metric": "7 tiers | max 9990",
        "max_z": 9990,
        "tiers": 7,
        "decls": 11,
        "severity": "warn",
        "detail": "11 decls across 3 sources; tiers [1, 2, 50, 60, 75, 999, 9990]"
      },
      {
        "category": "z1_ceiling",
        "axis": "W317 Layer Budget",
        "page": "recruiter-pack.html",
        "metric": "7 tiers | max 9990",
        "max_z": 9990,
        "tiers": 7,
        "decls": 11,
        "severity": "warn",
        "detail": "11 decls across 3 sources; tiers [1, 2, 50, 60, 75, 999, 9990]"
      },
      {
        "category": "z1_ceiling",
        "axis": "W317 Layer Budget",
        "page": "playground.html",
        "metric": "6 tiers | max 9990",
        "max_z": 9990,
        "tiers": 6,
        "decls": 11,
        "severity": "warn",
        "detail": "11 decls across 3 sources; tiers [1, 2, 50, 60, 999, 9990]"
      },
      {
        "category": "layer_ok",
        "axis": "W317 Layer Budget",
        "page": "eval-monitor-studio.html",
        "metric": "6 tiers | max 999",
        "max_z": 999,
        "tiers": 6,
        "decls": 10,
        "severity": "ok",
        "detail": "10 decls across 2 sources; tiers [1, 2, 40, 50, 60, 999]"
      },
      {
        "category": "z1_ceiling",
        "axis": "W317 Layer Budget",
        "page": "videos.html",
        "metric": "5 tiers | max 9990",
        "max_z": 9990,
        "tiers": 5,
        "decls": 5,
        "severity": "warn",
        "detail": "5 decls across 2 sources; tiers [40, 900, 910, 1200, 9990]"
      },
      {
        "category": "layer_ok",
        "axis": "W317 Layer Budget",
        "page": "adversarial-guardrail-rag-eval.html",
        "metric": "5 tiers | max 999",
        "max_z": 999,
        "tiers": 5,
        "decls": 9,
        "severity": "ok",
        "detail": "9 decls across 3 sources; tiers [1, 2, 50, 60, 999]"
      },
      {
        "category": "layer_ok",
        "axis": "W317 Layer Budget",
        "page": "adversarial-prompt-multimodal-injection-guardrail-precision-recall.html",
        "metric": "5 tiers | max 999",
        "max_z": 999,
        "tiers": 5,
        "decls": 9,
        "severity": "ok",
        "detail": "9 decls across 1 sources; tiers [1, 2, 50, 60, 999]"
      },
      {
        "category": "layer_ok",
        "axis": "W317 Layer Budget",
        "page": "agent-index.html",
        "metric": "5 tiers | max 999",
        "max_z": 999,
        "tiers": 5,
        "decls": 9,
        "severity": "ok",
        "detail": "9 decls across 1 sources; tiers [1, 2, 50, 60, 999]"
      },
      {
        "category": "layer_ok",
        "axis": "W317 Layer Budget",
        "page": "agent-zombie-trace-walkthrough.html",
        "metric": "5 tiers | max 999",
        "max_z": 999,
        "tiers": 5,
        "decls": 9,
        "severity": "ok",
        "detail": "9 decls across 3 sources; tiers [1, 2, 50, 60, 999]"
      },
      {
        "category": "layer_ok",
        "axis": "W317 Layer Budget",
        "page": "architecture.html",
        "metric": "5 tiers | max 999",
        "max_z": 999,
        "tiers": 5,
        "decls": 9,
        "severity": "ok",
        "detail": "9 decls across 1 sources; tiers [1, 2, 50, 60, 999]"
      },
      {
        "category": "z3_static",
        "axis": "W317 Z3 Static",
        "page": "h3-clip-showcase.html",
        "metric": "h3-clip-showcase.css:4 (.hs-skip:focus)",
        "max_z": 10,
        "tiers": 1,
        "decls": 1,
        "severity": "warn",
        "detail": "z-index:10 on a selector no style source of h3-clip-showcase.html positions (no non-static position: anywhere for this selector text) \u2014 ineffective on static boxes; caveat: may be a flex/grid item or positioned by JS/UA styles this static scan cannot see"
      },
      {
        "category": "w315_controls",
        "axis": "W315 Controls (0 err)",
        "page": "videos.html",
        "metric": "153 ctrls (152b / 1i)",
        "max_z": 0,
        "tiers": 0,
        "decls": 153,
        "severity": "ok",
        "detail": "All 152 <button> and 1 <input> controls carry explicit valid types and 0 inert submit modifiers (T1-T7 = 0)."
      },
      {
        "category": "w315_controls",
        "axis": "W315 Controls (0 err)",
        "page": "oss-tools-hub.html",
        "metric": "126 ctrls (89b / 37i)",
        "max_z": 0,
        "tiers": 0,
        "decls": 126,
        "severity": "ok",
        "detail": "All 89 <button> and 37 <input> controls carry explicit valid types and 0 inert submit modifiers (T1-T7 = 0)."
      },
      {
        "category": "w315_controls",
        "axis": "W315 Controls (0 err)",
        "page": "index.html",
        "metric": "97 ctrls (92b / 5i)",
        "max_z": 0,
        "tiers": 0,
        "decls": 97,
        "severity": "ok",
        "detail": "All 92 <button> and 5 <input> controls carry explicit valid types and 0 inert submit modifiers (T1-T7 = 0)."
      },
      {
        "category": "w315_controls",
        "axis": "W315 Controls (0 err)",
        "page": "playground.html",
        "metric": "74 ctrls (62b / 12i)",
        "max_z": 0,
        "tiers": 0,
        "decls": 74,
        "severity": "ok",
        "detail": "All 62 <button> and 12 <input> controls carry explicit valid types and 0 inert submit modifiers (T1-T7 = 0)."
      },
      {
        "category": "w315_controls",
        "axis": "W315 Controls (0 err)",
        "page": "rag-fuzz-payload-matrix-explorer.html",
        "metric": "67 ctrls (56b / 11i)",
        "max_z": 0,
        "tiers": 0,
        "decls": 67,
        "severity": "ok",
        "detail": "All 56 <button> and 11 <input> controls carry explicit valid types and 0 inert submit modifiers (T1-T7 = 0)."
      },
      {
        "category": "w315_controls",
        "axis": "W315 Controls (0 err)",
        "page": "grounding-overlay-lab.html",
        "metric": "64 ctrls (60b / 4i)",
        "max_z": 0,
        "tiers": 0,
        "decls": 64,
        "severity": "ok",
        "detail": "All 60 <button> and 4 <input> controls carry explicit valid types and 0 inert submit modifiers (T1-T7 = 0)."
      }
    ]
  },
  "pipeline_scripts": {
    "metric_chips": {
      "cards": 14,
      "chips": 29,
      "status": "OK",
      "rc": 0
    },
    "gf_atk_sim": {
      "bytes": 11180,
      "laws": 5,
      "status": "OK",
      "rc": 0
    },
    "glossary": {
      "terms_count": 5,
      "terms": [
        {
          "term": "ECE",
          "aliases": "expected calibration error",
          "words": 21
        },
        {
          "term": "Brier",
          "aliases": "brier score",
          "words": 19
        },
        {
          "term": "ASR",
          "aliases": "attack success rate, bypass rate",
          "words": 20
        },
        {
          "term": "TTFT",
          "aliases": "time to first token",
          "words": 23
        },
        {
          "term": "MTP",
          "aliases": "multi-token prediction, MTP head",
          "words": 22
        }
      ],
      "rc": 0
    },
    "case_digest": {
      "case_count": 6,
      "violations": 0,
      "digests": [
        {
          "slug": "qwen4-3toad-mtp-cache-agent914",
          "source": "site/case-studies/qwen4-3toad-mtp-cache-agent914.html",
          "problem_bullets": 1,
          "method_bullets": 1,
          "result_bullets": 2,
          "truncated": false
        },
        {
          "slug": "rdna4-moe-speculative-inference-failover",
          "source": "site/case-studies/rdna4-moe-speculative-inference-failover.html",
          "problem_bullets": 1,
          "method_bullets": 1,
          "result_bullets": 2,
          "truncated": false
        },
        {
          "slug": "realtime-multimodal-agent-chat-and-fleet-orchestration",
          "source": "site/case-studies/realtime-multimodal-agent-chat-and-fleet-orchestration.html",
          "problem_bullets": 1,
          "method_bullets": 1,
          "result_bullets": 2,
          "truncated": false
        },
        {
          "slug": "streaming-voice-vision-taint-a11y-verification",
          "source": "site/case-studies/streaming-voice-vision-taint-a11y-verification.html",
          "problem_bullets": 1,
          "method_bullets": 1,
          "result_bullets": 2,
          "truncated": false
        },
        {
          "slug": "unified-kv-vulkan-inference-recovery",
          "source": "site/case-studies/unified-kv-vulkan-inference-recovery.html",
          "problem_bullets": 1,
          "method_bullets": 1,
          "result_bullets": 2,
          "truncated": false
        },
        {
          "slug": "zero-flicker-viseme-motion-graph-avatar",
          "source": "site/case-studies/zero-flicker-viseme-motion-graph-avatar.html",
          "problem_bullets": 1,
          "method_bullets": 1,
          "result_bullets": 2,
          "truncated": false
        }
      ],
      "rc": 0
    },
    "reading_order": {
      "roles": 3,
      "entries_total": 17,
      "cards": [
        {
          "role": "ai-eval",
          "entries": 6,
          "status": "clean"
        },
        {
          "role": "red-team",
          "entries": 4,
          "status": "clean"
        },
        {
          "role": "agent-infra",
          "entries": 7,
          "status": "clean"
        }
      ],
      "rc": 0
    },
    "tour_digest": {
      "manifest_videos": 24,
      "spec_entries": 14,
      "metrics": 40,
      "tour_seconds": 702.25,
      "manifest_gaps": 10,
      "rc": 2
    },
    "intro_video": {
      "all_pass": true,
      "checks_passed": 10,
      "checks_total": 10,
      "duration_s": 96.708,
      "size_bytes": 5573337,
      "size_mib": 5.32,
      "resolution": "1920x1080",
      "fps": 24,
      "rc": 0
    },
    "hook_clips": [
      {
        "slug": "agent-zombie-trace-hook-12s",
        "title": "agent-zombie-trace",
        "bytes": 240459,
        "kb": 234.8,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "cua-ruler-bench-hook-12s",
        "title": "cua-ruler-bench",
        "bytes": 238232,
        "kb": 232.6,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "h3-video-eval-hook-12s",
        "title": "h3-video-eval",
        "bytes": 277335,
        "kb": 270.8,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "jepa-occlusion-probe-hook-12s",
        "title": "jepa-occlusion-probe",
        "bytes": 279740,
        "kb": 273.2,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "judge-drift-check-hook-12s",
        "title": "judge-drift-check",
        "bytes": 290640,
        "kb": 283.8,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "kv-slo-bench-hook-12s",
        "title": "kv-slo-bench",
        "bytes": 236248,
        "kb": 230.7,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "mcp-firewall-scan-hook-12s",
        "title": "mcp-firewall-scan",
        "bytes": 242258,
        "kb": 236.6,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      },
      {
        "slug": "rag-injection-fuzz-hook-12s",
        "title": "rag-injection-fuzz",
        "bytes": 271373,
        "kb": 265.0,
        "duration_s": 12.0,
        "resolution": "1280x720",
        "codec": "h264/yuv420p +faststart",
        "under_budget": true
      }
    ]
  },
  "scripts": [
    {
      "name": "svg_aria_title_desc_parity_cli.py",
      "dir": "l3-portfolio/scripts",
      "group": "l3-portfolio",
      "wave": "W168",
      "lines": 910,
      "bytes": 38987,
      "rc": 0,
      "cmd": "python3 ../scripts/svg_aria_title_desc_parity_cli.py --root site",
      "summary": "128 HTML files, 34 with SVG, 200 inline <svg> (134 decorative, 5 <title>, 1 <desc>): 0 E1/E2 errors, 41 advisories (1 A1 bare <desc>, 40 A4 complex undescribed)."
    },
    {
      "name": "html_picture_source_type_order_cli.py",
      "dir": "l3-portfolio/scripts",
      "group": "l3-portfolio",
      "wave": "W169",
      "lines": 643,
      "bytes": 26945,
      "rc": 0,
      "cmd": "python3 ../scripts/html_picture_source_type_order_cli.py --root site",
      "summary": "128 HTML files scanned: 0 <picture> chains on disk (honest zero-population PASS); enforces O1 unconditional-blocker, O2 legacy-before-modern, O3 WebP-before-AVIF, O4 dup-type."
    },
    {
      "name": "html_button_type_attr_cli.py",
      "dir": "l3-portfolio/scripts",
      "group": "l3-portfolio",
      "wave": "W315",
      "lines": 574,
      "bytes": 27093,
      "rc": 0,
      "cmd": "python3 ../scripts/html_button_type_attr_cli.py --root site",
      "summary": "128 pages, 2,597 controls (2,240 <button> + 357 <input>): 0 gate errors, 0 advisories across T1-T7; 0 absent/invalid input types, 0 inert submit modifiers."
    },
    {
      "name": "html_img_decoding_async_cli.py",
      "dir": "l3-portfolio/scripts",
      "group": "l3-portfolio",
      "wave": "W316",
      "lines": 502,
      "bytes": 23108,
      "rc": 0,
      "cmd": "python3 ../scripts/html_img_decoding_async_cli.py --root site",
      "summary": "128 pages, 109 <img> (101 async, 6 sync, 2 absent), 55 <source>, 357 <input>: 0 N1 errors, 1 N3 LCP advisory (videos.html:83 decoding=sync on first rendered <img>)."
    },
    {
      "name": "css_zindex_layer_budget_cli.py",
      "dir": "l3-portfolio/scripts",
      "group": "l3-portfolio",
      "wave": "W317",
      "lines": 620,
      "bytes": 28479,
      "rc": 0,
      "cmd": "python3 ../scripts/css_zindex_layer_budget_cli.py --root site",
      "summary": "128 pages, 64 CSS files, 736 z-index decls (731 file, 5 style-block, 0 inline): 0 Z4/Z5 errors, 225 advisories (80 Z1 >1000, 144 Z2 dup tiers, 1 Z3 static), 4 sprawl pages >8 tiers."
    },
    {
      "name": "build_card_metric_chips.py",
      "dir": "scripts",
      "group": "digest-chips",
      "wave": "W338",
      "lines": 174,
      "bytes": 7081,
      "rc": 0,
      "cmd": "python3 scripts/build_card_metric_chips.py --check",
      "summary": "14 flagship explainer cards, 29 ex-chip highlights byte-identical to CHIP_SPECS; 100% prose-substring provenance verified."
    },
    {
      "name": "build_gf_atk_sim_data.py",
      "dir": "scripts",
      "group": "digest-chips",
      "wave": "W72",
      "lines": 139,
      "bytes": 6109,
      "rc": 0,
      "cmd": "python3 scripts/build_gf_atk_sim_data.py --check",
      "summary": "11,180 B deterministic gf-atk-sim-data.js island verified in sync across 5 L1-L5 reconciliation laws (coverage, barrier, scorecard, ROC)."
    },
    {
      "name": "build_glossary_tooltips.py",
      "dir": "scripts",
      "group": "digest-chips",
      "wave": "W259",
      "lines": 218,
      "bytes": 8176,
      "rc": 0,
      "cmd": "python3 scripts/build_glossary_tooltips.py --check",
      "summary": "notes/tooltip-definitions.json in sync with 5 plain-English terms (ECE, Brier, ASR, TTFT, MTP); zero style-law or where_used violations."
    },
    {
      "name": "gen_case_digest.py",
      "dir": "scripts",
      "group": "digest-chips",
      "wave": "W319",
      "lines": 287,
      "bytes": 10851,
      "rc": 0,
      "cmd": "python3 scripts/gen_case_digest.py --format json",
      "summary": "6 subtree case-study pages extracted cleanly (Problem / What I Built / Measured Impact); 0 missing cards, 0 empty bullets, timestamp-free JSON."
    },
    {
      "name": "reading_order_card.py",
      "dir": "scripts",
      "group": "digest-chips",
      "wave": "W320",
      "lines": 195,
      "bytes": 8862,
      "rc": 0,
      "cmd": "python3 scripts/reading_order_card.py --json",
      "summary": "3 printable dark-theme role reading-order cards clean (ai-eval 6, red-team 4, agent-infra 7 = 17 entries, 0 broken hrefs or air-gap hits)."
    },
    {
      "name": "rebuild_intro_showcase_video.py",
      "dir": "scripts",
      "group": "video-clips",
      "wave": "Dir-A",
      "lines": 953,
      "bytes": 37669,
      "rc": 0,
      "cmd": "python3 scripts/rebuild_intro_showcase_video.py --verify-only --json",
      "summary": "10/10 verification gates pass: 1920x1080 H.264 yuv420p 24fps +faststart, 96.708s synced AAC audio, 5.32 MiB (<=12MB), MD5 archive + WebP/JPG posters intact."
    },
    {
      "name": "render_social_hook_clips.py",
      "dir": "scripts",
      "group": "video-clips",
      "wave": "W396",
      "lines": 653,
      "bytes": 30060,
      "rc": 0,
      "cmd": "python3 scripts/render_social_hook_clips.py --check",
      "summary": "8/8 deterministic 12.0s 1280x720 H.264 +faststart social-hook clips pass all ffprobe gates (236.2-290.6 KB each, all well under 1.2 MB ceiling)."
    },
    {
      "name": "tour_digest.py",
      "dir": "scripts",
      "group": "video-clips",
      "wave": "W321",
      "lines": 209,
      "bytes": 8908,
      "rc": 2,
      "cmd": "python3 scripts/tour_digest.py --json",
      "summary": "Honest rc=2 drift: 24 manifest videos vs 14 spec entries (40 metrics, 702.25s total) -> 10 manifest_gap findings awaiting spec refresh."
    }
  ]
};
