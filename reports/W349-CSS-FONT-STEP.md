# CSS font-size step-ratio audit (W349, mm2)

Schema `l3-portfolio/css-font-step/v1`. Pure stdlib, offline, byte-deterministic (`tools/css_font_step_ratio_cli.py`).

**This is not a WCAG check.** No success criterion covers type scales — WCAG 2.2 1.4.4 Resize Text asks for 200% scaling without loss, which fixed px sizes still pass under browser zoom. F1-F3 are the modular-scale laws (modularscale.com, the modularscale-sass ratio table, enhance.dev, styleframe.dev); F4/F5 are the legibility floor, the part that actually touches accessibility.

- **Verdict: FAIL** — 4 error-severity, 30 advisory, 41 exempt values, 0 unparsed.
- Inputs: 2 stylesheet(s), 457 `font-size` declarations of 6174 total.
- Base: **16px** — browser default 16px (enhance.dev modular-scale convention); no html/:root font-size override found in the inputs.
- Ladder: **42 distinct sizes, 41 rungs** (near-duplicate 4, gap 0, off-scale 28, <10px 2, <9px 0, 24 fluid endpoints included).
- Dominant named step: **minor-second** (34/37 gradable rungs); geometric mean 1.0509; units: clamp, px, rem, vw.

## Findings

| law | severity | title | detail |
|---|---|---|---|
| F1 | error | near-duplicate rung | 16.5px and 16.8px are 1.0182x apart, below 1 + --min-step 0.02: they render as the same text size at 100% zoom and only diverge when the user zooms, so one of them is a phantom rung. — `site/landing.css:241` |
| F1 | error | near-duplicate rung | 16.8px and 17px are 1.0119x apart, below 1 + --min-step 0.02: they render as the same text size at 100% zoom and only diverge when the user zooms, so one of them is a phantom rung. — `site/landing.css:1582` |
| F1 | error | near-duplicate rung | 21.6px and 22px are 1.0185x apart, below 1 + --min-step 0.02: they render as the same text size at 100% zoom and only diverge when the user zooms, so one of them is a phantom rung. — `site/landing.css:1565` |
| F1 | error | near-duplicate rung | 30px and 30.4px are 1.0133x apart, below 1 + --min-step 0.02: they render as the same text size at 100% zoom and only diverge when the user zooms, so one of them is a phantom rung. — `site/style.css:681` |
| F3 | advisory | off-scale rung | 11px -> 11.5px is 1.0455x; nearest named modular step is minor-second (1.067), off by 2.02% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:323` |
| F3 | advisory | off-scale rung | 11.5px -> 12px is 1.0435x; nearest named modular step is minor-second (1.067), off by 2.20% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:221` |
| F3 | advisory | off-scale rung | 12px -> 12.5px is 1.0417x; nearest named modular step is minor-second (1.067), off by 2.37% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:142` |
| F3 | advisory | off-scale rung | 12.5px -> 13px is 1.0400x; nearest named modular step is minor-second (1.067), off by 2.53% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:453` |
| F3 | advisory | off-scale rung | 13px -> 13.5px is 1.0385x; nearest named modular step is minor-second (1.067), off by 2.67% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:137` |
| F3 | advisory | off-scale rung | 13.5px -> 14px is 1.0370x; nearest named modular step is minor-second (1.067), off by 2.81% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:162` |
| F3 | advisory | off-scale rung | 14px -> 14.5px is 1.0357x; nearest named modular step is minor-second (1.067), off by 2.93% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:388` |
| F3 | advisory | off-scale rung | 14.5px -> 15px is 1.0345x; nearest named modular step is minor-second (1.067), off by 3.05% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:474` |
| F3 | advisory | off-scale rung | 15px -> 15.5px is 1.0333x; nearest named modular step is minor-second (1.067), off by 3.16% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:241` |
| F3 | advisory | off-scale rung | 15.5px -> 16px is 1.0323x; nearest named modular step is minor-second (1.067), off by 3.26% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:664` |
| F3 | advisory | off-scale rung | 16px -> 16.5px is 1.0312x; nearest named modular step is minor-second (1.067), off by 3.35% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:71` |
| F3 | advisory | off-scale rung | 17px -> 17.5px is 1.0294x; nearest named modular step is minor-second (1.067), off by 3.52% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:781` |
| F3 | advisory | off-scale rung | 17.5px -> 18px is 1.0286x; nearest named modular step is minor-second (1.067), off by 3.60% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:149` |
| F3 | advisory | off-scale rung | 18px -> 18.5px is 1.0278x; nearest named modular step is minor-second (1.067), off by 3.68% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:459` |
| F3 | advisory | off-scale rung | 18.5px -> 19px is 1.0270x; nearest named modular step is minor-second (1.067), off by 3.75% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:100` |
| F3 | advisory | off-scale rung | 21px -> 21.6px is 1.0286x; nearest named modular step is minor-second (1.067), off by 3.60% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:781` |
| F3 | advisory | off-scale rung | 22px -> 23px is 1.0455x; nearest named modular step is minor-second (1.067), off by 2.02% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:400` |
| F3 | advisory | off-scale rung | 23px -> 24px is 1.0435x; nearest named modular step is minor-second (1.067), off by 2.20% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:541` |
| F3 | advisory | off-scale rung | 24px -> 25px is 1.0417x; nearest named modular step is minor-second (1.067), off by 2.37% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:477` |
| F3 | advisory | off-scale rung | 25px -> 26px is 1.0400x; nearest named modular step is minor-second (1.067), off by 2.53% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:92` |
| F3 | advisory | off-scale rung | 26px -> 27px is 1.0385x; nearest named modular step is minor-second (1.067), off by 2.67% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:1044` |
| F3 | advisory | off-scale rung | 27px -> 28px is 1.0370x; nearest named modular step is minor-second (1.067), off by 2.81% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:496` |
| F3 | advisory | off-scale rung | 28px -> 29px is 1.0357x; nearest named modular step is minor-second (1.067), off by 2.93% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:906` |
| F3 | advisory | off-scale rung | 29px -> 30px is 1.0345x; nearest named modular step is minor-second (1.067), off by 3.05% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:129` |
| F3 | advisory | off-scale rung | 33px -> 34px is 1.0303x; nearest named modular step is minor-second (1.067), off by 3.44% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:132` |
| F3 | advisory | off-scale rung | 40px -> 44px is 1.1000x; nearest named modular step is major-second (1.125), off by 2.22% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:771` |
| F3 | advisory | off-scale rung | 44px -> 46px is 1.0455x; nearest named modular step is minor-second (1.067), off by 2.02% (tolerance 0.02), so this rung is not on any documented scale. — `site/style.css:98` |
| F3 | advisory | off-scale rung | 46px -> 60px is 1.3043x; nearest named modular step is perfect-fourth (1.333), off by 2.15% (tolerance 0.02), so this rung is not on any documented scale. — `site/landing.css:906` |
| F4 | advisory | small text | 9px (0.5625rem) is under --min-px 10 (declared 3x). — `site/landing.css:583` |
| F4 | advisory | small text | 9.5px (0.5938rem) is under --min-px 10 (declared 2x). — `site/landing.css:1035` |

## Ladder

| # | from px | to px | ratio | nearest named step | drift | flag |
|---|---|---|---|---|---|---|
| 1 | 9 | 9.5 | 1.0556 | minor-second (1.067) | 1.07% | ok |
| 2 | 9.5 | 10 | 1.0526 | minor-second (1.067) | 1.35% | ok |
| 3 | 10 | 10.5 | 1.0500 | minor-second (1.067) | 1.59% | ok |
| 4 | 10.5 | 11 | 1.0476 | minor-second (1.067) | 1.82% | ok |
| 5 | 11 | 11.5 | 1.0455 | minor-second (1.067) | 2.02% | off-scale |
| 6 | 11.5 | 12 | 1.0435 | minor-second (1.067) | 2.20% | off-scale |
| 7 | 12 | 12.5 | 1.0417 | minor-second (1.067) | 2.37% | off-scale |
| 8 | 12.5 | 13 | 1.0400 | minor-second (1.067) | 2.53% | off-scale |
| 9 | 13 | 13.5 | 1.0385 | minor-second (1.067) | 2.67% | off-scale |
| 10 | 13.5 | 14 | 1.0370 | minor-second (1.067) | 2.81% | off-scale |
| 11 | 14 | 14.5 | 1.0357 | minor-second (1.067) | 2.93% | off-scale |
| 12 | 14.5 | 15 | 1.0345 | minor-second (1.067) | 3.05% | off-scale |
| 13 | 15 | 15.5 | 1.0333 | minor-second (1.067) | 3.16% | off-scale |
| 14 | 15.5 | 16 | 1.0323 | minor-second (1.067) | 3.26% | off-scale |
| 15 | 16 | 16.5 | 1.0312 | minor-second (1.067) | 3.35% | off-scale |
| 16 | 16.5 | 16.8 | 1.0182 | minor-second (1.067) | 4.58% | near-duplicate |
| 17 | 16.8 | 17 | 1.0119 | minor-second (1.067) | 5.16% | near-duplicate |
| 18 | 17 | 17.5 | 1.0294 | minor-second (1.067) | 3.52% | off-scale |
| 19 | 17.5 | 18 | 1.0286 | minor-second (1.067) | 3.60% | off-scale |
| 20 | 18 | 18.5 | 1.0278 | minor-second (1.067) | 3.68% | off-scale |
| 21 | 18.5 | 19 | 1.0270 | minor-second (1.067) | 3.75% | off-scale |
| 22 | 19 | 20 | 1.0526 | minor-second (1.067) | 1.35% | ok |
| 23 | 20 | 21 | 1.0500 | minor-second (1.067) | 1.59% | ok |
| 24 | 21 | 21.6 | 1.0286 | minor-second (1.067) | 3.60% | off-scale |
| 25 | 21.6 | 22 | 1.0185 | minor-second (1.067) | 4.54% | near-duplicate |
| 26 | 22 | 23 | 1.0455 | minor-second (1.067) | 2.02% | off-scale |
| 27 | 23 | 24 | 1.0435 | minor-second (1.067) | 2.20% | off-scale |
| 28 | 24 | 25 | 1.0417 | minor-second (1.067) | 2.37% | off-scale |
| 29 | 25 | 26 | 1.0400 | minor-second (1.067) | 2.53% | off-scale |
| 30 | 26 | 27 | 1.0385 | minor-second (1.067) | 2.67% | off-scale |
| 31 | 27 | 28 | 1.0370 | minor-second (1.067) | 2.81% | off-scale |
| 32 | 28 | 29 | 1.0357 | minor-second (1.067) | 2.93% | off-scale |
| 33 | 29 | 30 | 1.0345 | minor-second (1.067) | 3.05% | off-scale |
| 34 | 30 | 30.4 | 1.0133 | minor-second (1.067) | 5.03% | near-duplicate |
| 35 | 30.4 | 33 | 1.0855 | minor-second (1.067) | 1.74% | ok |
| 36 | 33 | 34 | 1.0303 | minor-second (1.067) | 3.44% | off-scale |
| 37 | 34 | 38 | 1.1176 | major-second (1.125) | 0.65% | ok |
| 38 | 38 | 40 | 1.0526 | minor-second (1.067) | 1.35% | ok |
| 39 | 40 | 44 | 1.1000 | major-second (1.125) | 2.22% | off-scale |
| 40 | 44 | 46 | 1.0455 | minor-second (1.067) | 2.02% | off-scale |
| 41 | 46 | 60 | 1.3043 | perfect-fourth (1.333) | 2.15% | off-scale |

## Sizes

| px | rem | count | units | fluid endpoint | sample selectors |
|---|---|---|---|---|---|
| 9 | 0.5625 | 3 | px | no | body.landing-page .chip .ck {font-size:9px}, body.landing-page .vlab-ruler-x, body.landing-page .vlab-ruler-y {font-size:9px} |
| 9.5 | 0.5938 | 2 | px | no | body.landing-page .d-diagram .dt {font-size:9.5px}, body.landing-page .bento-plain b {font-size:9.5px} |
| 10 | 0.625 | 15 | px | no | body.landing-page .hero-signals b {font-size:10px}, body.landing-page .reel .bar {font-size:10px} |
| 10.5 | 0.6562 | 25 | px | no | body.landing-page .stage-tip .tip-cs {font-size:10.5px}, body.landing-page .me-kicker {font-size:10.5px} |
| 11 | 0.6875 | 44 | px | no | body.landing-page .hud-title {font-size:11px}, body.landing-page .hud-hint {font-size:11px} |
| 11.5 | 0.7188 | 45 | px | no | body.landing-page .eyebrow {font-size:11.5px}, body.landing-page .proof-ribbon span {font-size:11.5px} |
| 12 | 0.75 | 46 | px | no | body.landing-page .nav-shell .brand-name {font-size:12px}, body.landing-page .stage-tip .tip-metric {font-size:12px} |
| 12.5 | 0.7812 | 43 | px | no | body.landing-page .intro-actions .btn {font-size:12.5px}, body.landing-page .intro-tbtn {font-size:12.5px} |
| 13 | 0.8125 | 54 | px | no | body.landing-page .nav-shell .brand-mark {font-size:13px}, body.landing-page .btn.nav-ask {font-size:13px} |
| 13.5 | 0.8438 | 34 | px | no | body.landing-page .nav-links a {font-size:13.5px}, body.landing-page .btn {font-size:13.5px} |
| 14 | 0.875 | 24 | px | no | body.landing-page .intro-noscript {font-size:14px}, body.landing-page .ex-search input {font-size:14px} |
| 14.5 | 0.9062 | 23 | px | no | body.landing-page .me-title {font-size:14.5px}, body.landing-page .sys-card h3 {font-size:14.5px} |
| 15 | 0.9375 | 8 | clamp, px, vw | yes | body.landing-page .lede {font-size:clamp(15px,1.08vw,16.5px)}, body.landing-page .foot-mark {font-size:15px} |
| 15.5 | 0.9688 | 11 | clamp, px, vw | yes | body.landing-page .cards.is-list .card h3 {font-size:15.5px}, body.landing-page .vp-delta-card h3 {font-size:15.5px} |
| 16 | 1 | 12 | clamp, px, vw | yes | body.landing-page {font-size:16px}, body.landing-page .contact-copy > p {font-size:16px} |
| 16.5 | 1.0312 | 3 | clamp, px, vw | yes | body.landing-page .lede {font-size:clamp(15px,1.08vw,16.5px)}, body.landing-page .bento h3 {font-size:16.5px} |
| 16.8 | 1.05 | 1 | rem | no | body.landing-page .vlab-card h4 {font-size:1.05rem} |
| 17 | 1.0625 | 5 | clamp, px, vw | yes | body.landing-page .studio-spotlight h3 {font-size:clamp(17px,1.9vw,21px)}, .study h3 {font-size:17px} |
| 17.5 | 1.0938 | 2 | px | no | .card h3 {font-size:17.5px}, .sys-card h3 {font-size:17.5px} |
| 18 | 1.125 | 5 | clamp, px, vw | yes | body.landing-page .intro-head h2 {font-size:18px}, body.landing-page .ht-m .v {font-size:18px} |
| 18.5 | 1.1562 | 1 | clamp, px, vw | yes | .lede {font-size:clamp(15.5px,1.65vw,18.5px)} |
| 19 | 1.1875 | 5 | clamp, px, vw | yes | body.landing-page .proof-ribbon strong {font-size:19px}, body.landing-page .contact-card h3 {font-size:19px} |
| 20 | 1.25 | 3 | px | no | body.landing-page .vp-gallery-head h3 {font-size:20px}, .pm-pillar h3 {font-size:20px} |
| 21 | 1.3125 | 5 | clamp, px, vw | yes | body.landing-page .studio-spotlight h3 {font-size:clamp(17px,1.9vw,21px)}, .study h2 {font-size:21px} |
| 21.6 | 1.35 | 1 | clamp, rem, vw | yes | body.landing-page .vlab-head h3 {font-size:clamp(1.35rem,2.4vw,1.9rem)} |
| 22 | 1.375 | 6 | clamp, px, vw | yes | body.landing-page .intro-head h2 {font-size:22px}, body.landing-page .drawer-close {font-size:22px} |
| 23 | 1.4375 | 1 | clamp, px, vw | yes | .demo-reel-heading {font-size:clamp(19px,2.2vw,23px)} |
| 24 | 1.5 | 4 | clamp, px, vw | yes | body.landing-page .me-val {font-size:24px}, body.landing-page .drawer-inner h2 {font-size:clamp(24px,3vw,34px)} |
| 25 | 1.5625 | 1 | clamp, px, vw | yes | body.landing-page h2 {font-size:clamp(25px,2.8vw,38px)} |
| 26 | 1.625 | 1 | px | no | body.landing-page .ask-inner h2 {font-size:26px} |
| 27 | 1.6875 | 2 | clamp, px, vw | yes | .intro-head h2,.hb-head h3 {font-size:clamp(21px,2.7vw,27px)}, h1 {font-size:clamp(22px,6.0vw,27px)} |
| 28 | 1.75 | 3 | clamp, px, vw | yes | body.landing-page .contact-copy h2 {font-size:clamp(28px,3.4vw,46px)}, h1 {font-size:clamp(28px,3.8vw,44px)} |
| 29 | 1.8125 | 1 | px | no | .stat .n {font-size:29px} |
| 30 | 1.875 | 1 | clamp, px, vw | yes | h1 {font-size:clamp(24px,6.2vw,30px)} |
| 30.4 | 1.9 | 1 | clamp, rem, vw | yes | body.landing-page .vlab-head h3 {font-size:clamp(1.35rem,2.4vw,1.9rem)} |
| 33 | 2.0625 | 1 | clamp, px, vw | yes | h2 {font-size:clamp(24px,3.2vw,33px)} |
| 34 | 2.125 | 2 | clamp, px, vw | yes | body.landing-page h1 {font-size:clamp(34px,4.5vw,60px)}, body.landing-page .drawer-inner h2 {font-size:clamp(24px,3vw,34px)} |
| 38 | 2.375 | 1 | clamp, px, vw | yes | body.landing-page h2 {font-size:clamp(25px,2.8vw,38px)} |
| 40 | 2.5 | 1 | px | no | .im-timer {font-size:40px} |
| 44 | 2.75 | 2 | clamp, px, vw | yes | h1 {font-size:clamp(28px,3.8vw,44px)}, .ar-hero h1 {font-size:clamp(28px,4.0vw,44px)} |
| 46 | 2.875 | 1 | clamp, px, vw | yes | body.landing-page .contact-copy h2 {font-size:clamp(28px,3.4vw,46px)} |
| 60 | 3.75 | 1 | clamp, px, vw | yes | body.landing-page h1 {font-size:clamp(34px,4.5vw,60px)} |

## Exemptions (E1 — never convicted, always disclosed)

| reason | count |
|---|---|
| fluid_declarations | 17 |
| em_or_percent | 2 |
| keyword | 3 |
| zero | 0 |
| print_scoped | 19 |
| font_face_descriptor | 0 |

Exit code semantics: 0 = no errors; 2 = errors, --strict-advisories promotion, or vacuous input (< 2 distinct sizes). 1 = unreadable input.
