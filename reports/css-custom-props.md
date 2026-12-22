# CSS custom-property audit (W176)

- root: `site`
- CSS files scanned: 4 (eval-monitor-studio.css, landing.css, playground.css, style.css)
- HTML files scanned: 60
- distinct declared tokens: 114 (311 declaration sites)
- var() references: 3767 (113 distinct tokens referenced)
- findings: 1  advisories: 0  by_law: {'U1': 1}

## U1 custom_prop_unused — declared, never referenced

- `--l-glow-em` — declared at `landing.css`:31,55
