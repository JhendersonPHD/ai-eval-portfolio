# SVG viewBox / title HOST audit — `site`

Schema `l3-portfolio/svg-viewbox-title-host/v1` · 163 files (147 html, 16 svg) · 216 svg roots · 232 viewBox attrs · 116 svg titles · 146 head titles

**Errors** — H1: 0 · H2: 0 · H3: 0 · H4: 0 · H5: 1

## ERROR (1)
- `site/grounding-pareto-frontier.html:131` **H5 body_title_swallows_tail** — HTML <title> in the body: the in-body insertion mode routes it to the in-head rules, which run the RCDATA algorithm, so every byte up to the next </title> (or to end of file) is consumed as title text and the rest of the page never renders

_ADVISORY: none_
