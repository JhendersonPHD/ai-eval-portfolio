# SVG accessibility audit — `ops/qa/svg_a11y_fixture`

4 page(s); 11 svg element(s); 14 finding(s).

Summary: svg_blank_aria_label x1, svg_decorative_with_name x1, svg_missing_accessible_name x4, svg_missing_role_img x3, svg_missing_viewbox x4, svg_missing_xmlns x1

| Pri | Page | Line | Kind | Found | Fix |
|-----|------|------|------|-------|-----|
| P1 | bad.html | 3 | svg_missing_accessible_name | role=- aria-label=- title=no viewBox=- | add a <title> child or a non-blank aria-label to the <svg> |
| P1 | bad.html | 3 | svg_missing_role_img | role=- aria-label=- title=no viewBox=- | add role="img" to the <svg> (or aria-hidden="true" if decorative) |
| P1 | bad.html | 3 | svg_missing_viewbox | role=- aria-label=- title=no viewBox=- | add a viewBox="min-x min-y width height" to the <svg> |
| P1 | bad.html | 4 | svg_missing_accessible_name | role=img aria-label=(blank) title=no viewBox=0 0 8 8 | add a <title> child or a non-blank aria-label to the <svg> |
| P1 | bad.html | 6 | svg_missing_viewbox | role=- aria-label=- title=no viewBox=- | add a viewBox="min-x min-y width height" to the <svg> |
| P1 | bad.html | 7 | svg_missing_accessible_name | role=- aria-label=- title=no viewBox=0 0 8 8 | add a <title> child or a non-blank aria-label to the <svg> |
| P1 | bad.html | 7 | svg_missing_role_img | role=- aria-label=- title=no viewBox=0 0 8 8 | add role="img" to the <svg> (or aria-hidden="true" if decorative) |
| P1 | bad.html | 8 | svg_missing_viewbox | role=img aria-label=- title=yes viewBox=- | add a viewBox="min-x min-y width height" to the <svg> |
| P1 | bad.svg | 1 | svg_missing_accessible_name | role=- aria-label=- title=no viewBox=- | add a <title> child or a non-blank aria-label to the <svg> |
| P1 | bad.svg | 1 | svg_missing_role_img | role=- aria-label=- title=no viewBox=- | add role="img" to the <svg> (or aria-hidden="true" if decorative) |
| P1 | bad.svg | 1 | svg_missing_viewbox | role=- aria-label=- title=no viewBox=- | add a viewBox="min-x min-y width height" to the <svg> |
| P2 | bad.html | 4 | svg_blank_aria_label | role=img aria-label=(blank) title=no viewBox=0 0 8 8 | give aria-label non-blank text, or drop the attribute |
| P2 | bad.svg | 1 | svg_missing_xmlns | role=- aria-label=- title=no viewBox=- | add xmlns="http://www.w3.org/2000/svg" to the root <svg> |
| P3 | bad.html | 5 | svg_decorative_with_name | role=presentation aria-label=- title=yes viewBox=0 0 8 8 | drop the <title>/aria-label or the decorative role (contradiction) |
