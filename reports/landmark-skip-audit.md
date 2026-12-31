# Landmark & skip-link audit

- Source: tools/check_landmark_skip_example.html
- Schema: l3-portfolio/landmark-skip/v1
- Census: main_elements=2, nav_elements=2, labelled_navs=1, skip_links=2

## Findings (laws)

- main_multiple @ L16: second-or-later <main>; each page should expose exactly one main landmark
- nav_unlabeled @ L19: <nav> at line 19 has neither aria-label nor aria-labelledby; multiple navs become indistinguishable to assistive tech
- skip_dead_target @ L22: skip link href="#main" matches no id in the document; the jump lands nowhere

## Advisories (rc-neutral)

- skip_link_not_first @ L22: skip link href="#main" is not the first <a> in document order; keyboard users tab through other links before reaching it

Verdict: 3 finding(s), 1 advisory(ies) - rc 1
