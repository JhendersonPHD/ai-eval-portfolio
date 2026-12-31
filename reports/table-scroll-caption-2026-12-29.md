# Benchmark-table scroll-wrapper & caption audit (W504)

Schema `l3-portfolio/table-scroll-caption/v1` · root `site` · wide = >= 6 cols or >= 640px

Pages audited: **146** · wide tables: **68** · ERROR: **0** · advisories: **40**

|law|count|
|---|---|
|T4|40|

## Findings

- **T4 ADVISORY** `benchmark-repro-oss-lab.html:168` caption — non-empty caption 'All 16 seeded benchmarks executed offlin' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `benchmark-repro-oss-lab.html:249` caption — non-empty caption 'Combined citation coverage (check_benchm' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `benchmark-repro-oss-lab.html:332` caption — non-empty caption 'All 8 walkthrough social-hook assets fro' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `benchmark-repro-oss-lab.html:417` caption — non-empty caption 'Exact line counts, byte sizes, exit code' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `calibration-pareto-safety-eval-lab.html:168` caption — non-empty caption 'Combined synthetic calibration bins (rel' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `calibration-pareto-safety-eval-lab.html:268` caption — non-empty caption 'Combined synthetic judge-agreement suite' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `calibration-pareto-safety-eval-lab.html:288` caption — non-empty caption 'Exact 1-gram through 4-gram token overla' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `calibration-pareto-safety-eval-lab.html:369` caption — non-empty caption 'Combined synthetic Pareto frontier model' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `calibration-pareto-safety-eval-lab.html:473` caption — non-empty caption 'Synthetic reference safety evaluation fi' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `canonical-csp-keyboard-lab.html:397` caption — non-empty caption 'Read-only metadata for the eight stdlib ' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `case-study-readability-lab.html:379` caption — non-empty caption 'Read-only metadata for the eight ../scri' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `casestudy-jsonld-atom-syndication-lab.html:171` caption — non-empty caption 'Live site/ Article/TechArticle & Breadcr' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `casestudy-jsonld-atom-syndication-lab.html:254` caption — non-empty caption 'Live site/ OG/Twitter character measurem' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `casestudy-jsonld-atom-syndication-lab.html:338` caption — non-empty caption 'Live case_study_stats.py word, heading a' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `casestudy-jsonld-atom-syndication-lab.html:422` caption — non-empty caption 'Live site/feed.xml, site/sitemap.xml and' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `cwv-csp-print-hygiene-lab.html:168` caption — non-empty caption 'Combined Core Web Vitals snapshots (cwv_' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `cwv-csp-print-hygiene-lab.html:268` caption — non-empty caption 'Strict CSP policy directives (build_csp_' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `cwv-csp-print-hygiene-lab.html:366` caption — non-empty caption 'Combined chart/CSS contrast ratios, redu' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `cwv-csp-print-hygiene-lab.html:467` caption — non-empty caption 'Combined latency tail-regression diffs, ' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `eval-schema-transcript-lab.html:169` caption — non-empty caption 'Live findings from scripts/validate_eval' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `eval-schema-transcript-lab.html:271` caption — non-empty caption 'Live findings from check_json_precision.' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `jsonld-sitemap-readability-lab.html:169` caption — non-empty caption 'Representative live findings from check_' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `jsonld-sitemap-readability-lab.html:189` caption — non-empty caption 'Live summary counts across all four View' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `jsonld-sitemap-readability-lab.html:271` caption — non-empty caption 'Live findings from check_sitemap_sync.py' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `jsonld-sitemap-readability-lab.html:370` caption — non-empty caption 'Live metrics from check_case_study_reada' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `jsonld-sitemap-readability-lab.html:390` caption — non-empty caption 'Filtered index readability blocks from c' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `jsonld-social-schema-lab.html:373` caption — non-empty caption 'Read-only metadata for the eight scripts' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `media-font-budget-lab.html:410` caption — non-empty caption 'Read-only metadata for the eight ../scri' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `mobile-cls-weight-a11y-lab.html:165` caption — non-empty caption 'Live check_mobile_390.py tap-target coun' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `print-viewport-iframe-nav-a11y-lab.html:168` caption — non-empty caption 'Live W170 print-theme token contrast mea' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `print-viewport-iframe-nav-a11y-lab.html:268` caption — non-empty caption 'Combined live W171 placement findings (8' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `print-viewport-iframe-nav-a11y-lab.html:367` caption — non-empty caption 'Combined live W172 aria-current parity, ' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `print-viewport-iframe-nav-a11y-lab.html:469` caption — non-empty caption 'Live site/ prospective baselines and syn' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `responsive-srcset-fieldset-lab.html:168` caption — non-empty caption 'Twelve deterministic HTML scenarios exec' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `responsive-srcset-fieldset-lab.html:249` caption — non-empty caption 'W164 OG card safe-margin descriptor eval' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `responsive-srcset-fieldset-lab.html:330` caption — non-empty caption 'All 8 live L7 orphan-legend advisories e' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `responsive-srcset-fieldset-lab.html:433` caption — non-empty caption 'Final 4 unwired reports/*.json audits wi' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `svg-picture-zindex-a11y-lab.html:169` caption — non-empty caption 'Live findings from l3-portfolio/scripts/' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `svg-picture-zindex-a11y-lab.html:189` caption — non-empty caption 'Complete law definitions, severities, an' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
- **T4 ADVISORY** `svg-picture-zindex-a11y-lab.html:269` caption — non-empty caption 'All 15 <img>-bearing portfolio pages fro' scrolls out of view (not position:sticky, wrapper unnamed): benchmark units/source vanish when scrolled right
