# Img asset-keyed policy drift audit

- schema: `l3-portfolio/img-asset-policy-drift/v1`
- root: `site`  fold-imgs: 3  max-occurrences: unlimited  ratio-tol: 0.01
- pages: 145 (read errors: 0)  imgs checked: 109  rendered: 108
- keyed assets: 82  multi-occurrence: 22  single-occurrence: 60  unresolvable src imgs: 4
- findings: 2  by_law: {"F3": 1, "F4": 1}
- advisories: 3  by_law: {"A2": 1, "A3": 1, "A4": 1}
- verdict: FINDINGS

## Findings

|key|law|kind|occurrences|pages|states|
|---|---|---|---|---|---|
|media/videos/hero-project-overview-30s.webp|F3|loading_policy_drift|2|videos.html|`{"decoding": ["auto", "sync"], "dims": ["1280x720"], "loading": ["auto", "eager"], "reserved": ["True"]}`|
|media/videos/hero-project-overview-30s.webp|F4|decoding_policy_drift|2|videos.html|`{"decoding": ["auto", "sync"], "dims": ["1280x720"], "loading": ["auto", "eager"], "reserved": ["True"]}`|

## Occurrence detail

### F3 loading_policy_drift — `media/videos/hero-project-overview-30s.webp`

|page|line|ordinal|loading|decoding|reserved|width|height|
|---|---|---|---|---|---|---|---|
|videos.html|83|6|eager|sync|True|1280|720|
|videos.html|129|48|auto|auto|True|1280|720|

### F4 decoding_policy_drift — `media/videos/hero-project-overview-30s.webp`

|page|line|ordinal|loading|decoding|reserved|width|height|
|---|---|---|---|---|---|---|---|
|videos.html|83|6|eager|sync|True|1280|720|
|videos.html|129|48|auto|auto|True|1280|720|

## Advisories (rc-neutral)

|law|kind|key|pages|count|detail|
|---|---|---|---|---|---|
|A2|drift_in_single_page|media/videos/hero-project-overview-30s.webp|videos.html|-|all conflicting occurrences live on one page — a same-page template loop bug, narrower blast radius than cross-page drift|
|A3|unresolvable_src|-|-|4|imgs whose src is data:/blob:/remote/absolute/empty: no asset key, so no drift verdict is possible (counted, never guessed)|
|A4|single_occurrence_asset|-|-|60|keyed assets occurring exactly once: this axis is silent for them by construction|

This CLI compares occurrences of ONE asset against each other. It never judges whether loading=lazy / decoding=async / width+height are present on an individual image: that is owned by check_img_lazy_cls.py (W345), check_img_lazy_loading.py (W100), check_img_loading_attrs.py (W113), img_lazy_loading_audit_cli.py (W438), check_img_lazy_policy.py (W200) and tools/cls_dimension_lint.py (W350).
