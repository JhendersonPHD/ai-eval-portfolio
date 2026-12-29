# css_breakpoint_device_ladder_cli — report

Schema `l3-portfolio/css-breakpoint-device-ladder/v1` v1.0.0. Findings: **0 errors, 180 advisories** (by law {'M1': 0, 'M2': 0, 'M3': 0, 'A1': 180}).

## Device ladder histogram (files firing >= 1 query)

|width|band|files firing|
|---|---|---|
|320px|phone|115|
|360px|phone|115|
|375px|phone|115|
|390px|phone|115|
|414px|phone|115|
|440px|phone|104|
|768px|tablet|71|
|834px|tablet|70|
|1024px|tablet|5|
|1280px|desktop|1|
|1440px|desktop|1|

## Census

- `files`: 230
- `files_with_queries`: 115
- `queries`: 236
- `skipped_nonwidth`: 0
- `unsatisfiable`: 0
- `rem_bounds`: 0
- `postures`: {'mobile-first': 0, 'desktop-first': 114, 'mixed': 1, 'static': 115}

## Findings

|law|severity|file|line|width|device|detail|
|---|---|---|---|---|---|---|
|A1|advisory|a11y-landmark-motion-lab.css|976|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|a11y-landmark-motion-lab.css|988|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|agent-safety-lab.css|826|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|agent-safety-lab.css|837|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|agent-trajectory-lab.css|839|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|agent-trajectory-lab.css|852|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|agent-zombie-trace-waterfall-demo.html|255|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|architecture-map.html|196|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|asset-budget-citation-lab.css|969|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|asset-budget-citation-lab.css|983|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|audit-sample-deliverable.html|114|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|audit-scope-estimator.html|276|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|audit-sow.html|106|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|audit-sprint.html|192|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|audit.html|151|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|audit.html|178|900px|iPad Pro 11 portrait|bound 900px is >32.0px from every ladder width (nearest iPad Pro 11 portrait)|
|A1|advisory|benchmark-playgrounds.css|846|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|benchmark-playgrounds.css|858|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|benchmark-promptdiff-telemetry-lab.css|879|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|benchmark-promptdiff-telemetry-lab.css|896|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|benchmark-repro-oss-lab.css|864|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|benchmark-repro-oss-lab.css|881|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|benchmark-seed-delta-h3-lra-pacing-lab.css|938|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|calibration-pareto-lab.css|973|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|calibration-pareto-lab.css|986|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|calibration-pareto-safety-eval-lab.css|876|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|calibration-pareto-safety-eval-lab.css|893|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|canonical-csp-keyboard-lab.css|816|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|canonical-csp-keyboard-lab.css|828|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|qwen4-3toad-mtp-cache-agent914.html|39|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|rdna4-moe-speculative-inference-failover.html|54|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|streaming-voice-vision-taint-a11y-verification.html|73|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|zero-flicker-viseme-motion-graph-avatar.html|75|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|case-study-readability-lab.css|814|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|case-study-readability-lab.css|826|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|case-study-taxonomy-lab.css|983|900px|iPad Pro 11 portrait|bound 900px is >32.0px from every ladder width (nearest iPad Pro 11 portrait)|
|A1|advisory|case-study-taxonomy-lab.css|993|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|casestudy-jsonld-atom-syndication-lab.css|879|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|casestudy-jsonld-atom-syndication-lab.css|896|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|cli-mobile-telemetry-lab.css|859|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|cli-mobile-telemetry-lab.css|870|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|client-kit.css|1022|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|client-kit.css|1041|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|crawl-canonical-jsonld-lab.css|882|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|crawl-canonical-jsonld-lab.css|894|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|csr-tier.css|80|480px|iPhone 16 Pro Max|bound 480px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|cua-dpr-sticky-explorer.html|123|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|cua-grounding-lab.css|912|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|cua-grounding-lab.css|926|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|cwv-csp-print-hygiene-lab.css|876|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|cwv-csp-print-hygiene-lab.css|893|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|datalist-dialog-time-output-contrast-lab.css|882|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|datalist-dialog-time-output-contrast-lab.css|896|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|dom-action-replay-validator.html|55|480px|iPhone 16 Pro Max|bound 480px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|edb.css|68|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|eval-monitor-studio.css|1267|1120px|iPad landscape|bound 1120px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|eval-pareto-ci-tiebreak-h3-telemetry-lab.css|883|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|eval-pareto-ci-tiebreak-h3-telemetry-lab.css|897|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|eval-reliability-lab.css|932|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|eval-reliability-lab.css|946|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|eval-schema-transcript-lab.css|865|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|eval-schema-transcript-lab.css|882|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|exec-brief-grant-evidence-budget-lab.css|879|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|exec-brief-grant-evidence-budget-lab.css|893|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|gf-atk.css|55|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|grounding-overlay-lab.css|933|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|grounding-overlay-lab.css|944|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|grounding-pareto-frontier.html|57|480px|iPhone 16 Pro Max|bound 480px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|h3-clip-showcase.css|81|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|h3-seam-lipsync-explorer.html|64|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|h3t.css|50|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|hallucination-frontier-lab.css|860|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|hallucination-frontier-lab.css|872|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|hook12.css|12|480px|iPhone 16 Pro Max|bound 480px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|img-policy-budget-canonical-csp-videoobject-lab.css|938|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|index.html|1291|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|inference-economics-lab.css|925|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|inference-economics-lab.css|940|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|jepa-vs-llm-eval-translation-matrix.html|244|720px|iPad mini portrait|bound 720px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|jepa-vs-llm-eval-translation-matrix.html|788|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|jepa-vs-llm-eval-translation-matrix.html|795|540px|iPhone 16 Pro Max|bound 540px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|joc.css|59|480px|iPhone 16 Pro Max|bound 480px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|jsonld-sitemap-readability-lab.css|865|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|jsonld-sitemap-readability-lab.css|882|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|jsonld-social-schema-lab.css|812|960px|iPad landscape|bound 960px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|jsonld-social-schema-lab.css|824|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|judge-drift-lab.css|857|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|judge-drift-lab.css|868|640px|iPad mini portrait|bound 640px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|kappa-calculator.css|822|560px|iPhone 16 Pro Max|bound 560px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|kv-slo-cliff-explorer.html|81|720px|iPad mini portrait|bound 720px is >32.0px from every ladder width (nearest iPad mini portrait)|
|A1|advisory|kv-slo-cliff.css|83|480px|iPhone 16 Pro Max|bound 480px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|kv-slo-envelope-demo.html|69|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|kv-slo-sim.css|77|600px|iPhone 16 Pro Max|bound 600px is >32.0px from every ladder width (nearest iPhone 16 Pro Max)|
|A1|advisory|landing.css|145|1080px|iPad landscape|bound 1080px is >32.0px from every ladder width (nearest iPad landscape)|
|A1|advisory|landing.css|300|1180px|Laptop|bound 1180px is >32.0px from every ladder width (nearest Laptop)|
|A1|advisory|landing.css|651|1200px|Laptop|bound 1200px is >32.0px from every ladder width (nearest Laptop)|
|A1|advisory|landing.css|652|1239px|Laptop|bound 1239px is >32.0px from every ladder width (nearest Laptop)|
|A1|advisory|landing.css|655|900px|iPad Pro 11 portrait|bound 900px is >32.0px from every ladder width (nearest iPad Pro 11 portrait)|
|A1|advisory|landing.css|655|1179px|Laptop|bound 1179px is >32.0px from every ladder width (nearest Laptop)|
|A1|advisory|landing.css|739|980px|iPad landscape|bound 980px is >32.0px from every ladder width (nearest iPad landscape)|

_truncated at --max-examples_
