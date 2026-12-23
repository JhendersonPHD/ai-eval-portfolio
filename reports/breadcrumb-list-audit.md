# BreadcrumbList audit

- Source: tools/check_breadcrumb_list_example.json
- Schema: l3-portfolio/breadcrumb-list/v1
- Census: breadcrumb_lists=2, elements=5, positions_present=5, https_items=2, names_present=4

## Findings (laws)

- breadcrumb_multiple @ L13 list 2 element 0: second-or-later BreadcrumbList; a page exposes one trail
- item_url_not_https @ L9 list 1 element 3: item URL "http://jonathonhendersonphd.com/tools/eval-cost-estimator.html" does not start with https://; rich results want absolute https URLs
- name_missing @ L16 list 2 element 2: ListItem has no non-empty name; the trail segment is invisible to users
- position_not_contiguous @ L9 list 1 element 3: position 4 at document index 3; positions must run 1..N contiguously

## Advisories (rc-neutral)

- first_item_missing_url @ L15 list 2 element 1: first breadcrumb carries no item URL; a plain-text home is common but unlinked

Verdict: 4 finding(s), 1 advisory(ies) - rc 1
