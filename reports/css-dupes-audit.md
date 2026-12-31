# CSS unused-vars & duplicate-selector audit

- schema: `l3-portfolio/css-dupes/v1`
- site: `/dev/shm/pytest-of-jonathon/pytest-29466/test_p21_md_emits_reports0/site`
- CSS files: 1; HTML files: 0
- custom props declared: 1; distinct var() refs: 0
- read errors: 0
- findings: 1; advisories: 0
- by_kind: `{"custom_prop_unused": 1}`
- clean: False

## Findings

| page | law | kind | line | detail |
|---|---|---|---|---|
| a.css | D1 | custom_prop_unused | 1 | --d declared at a.css:1; zero var() references corpus-wide |
