# Resume print page-budget & orphan audit

- schema: `l3-portfolio/resume-print-budget/v1`
- pages scanned: 1
- findings: 0 (break_inside_missing=0, oversized_section=0)
- advisories: 1 (widows_orphans_missing=1)
- page budget: 62 lines (261mm / 4.2mm)

## Advisories (never move rc)

- `runs/resume-print/cv.html` widows_orphans_missing - print scope declares no orphans:/widows: line control

## Section estimates (lines)

- `runs/resume-print/cv.html` 'Experience': 17
- `runs/resume-print/cv.html` 'Education': 7
- `runs/resume-print/cv.html` 'Skills': 4
- `runs/resume-print/cv.html` 'Summary': 4
