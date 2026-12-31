# Table sticky / scroll-axis audit (`l3-portfolio/table-sticky-scrollaxis/v1`)

root `site` | knobs min_cols=6 min_width_px=640
files 146 | tables 415 (wide 68, presentation-exempt 0) | sticky cells 3 (v-offset 3, h-offset 0, viewport-stuck v/h 0/0, no-offset 0, transparent-bg 0)

No findings: every sticky cell resolves to a scrollport with a real stick range or to the viewport, and every overflow declaration is a valid keyword.
