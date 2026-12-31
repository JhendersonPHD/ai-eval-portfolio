# svg-a11y audit

- schema: l3-portfolio/svg-a11y/v1
- files_scanned: 1
- svgs_total: 7
- decorative_total: 1
- S1 svg_missing_role_img: 1
- S2 svg_missing_accessible_name: 3
- S3 svg_title_empty: 1
- S4 svg_labelledby_dangling: 1
- A1 svg_double_name (advisory): 1

## tools/check_svg_a11y_example.html

- svgs: 7 (decorative 1) | findings: 6 | advisories: 1

### SVGs

- line 5 role=img aria-label=None aria-labelledby=None title=Clean chart
- line 6 role=None aria-label=None aria-labelledby=None title=No role chart
- line 7 role=img aria-label=None aria-labelledby=None title=None
- line 8 role=img aria-label=None aria-labelledby=None title=   
- line 9 role=img aria-label=None aria-labelledby=ghost title=None
- line 10 role=None aria-label=None aria-labelledby=None title=None decorative
- line 11 role=img aria-label=Double named aria-labelledby=None title=Double

### Findings

- S1 svg_missing_role_img @ line 6: inline SVG without role="img"
- S2 svg_missing_accessible_name @ line 7: no accessible name (aria-label, resolvable aria-labelledby, or non-empty <title>)
- S2 svg_missing_accessible_name @ line 8: no accessible name (aria-label, resolvable aria-labelledby, or non-empty <title>)
- S3 svg_title_empty @ line 8: <title> is present but empty
- S2 svg_missing_accessible_name @ line 9: no accessible name (aria-label, resolvable aria-labelledby, or non-empty <title>)
- S4 svg_labelledby_dangling @ line 9: aria-labelledby references missing id(s): ghost

### Advisories

- A1 svg_double_name @ line 11: ARIA name and <title> both present — keep one accessible-name source
