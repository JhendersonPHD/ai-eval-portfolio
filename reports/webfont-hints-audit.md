# Webfont hints audit

- Source: /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/tools/check_webfont_hints_example.html
- Schema: l3-portfolio/webfont-hints/v1
- Census: font_preloads_seen=2, fontface_blocks_seen=3, fontface_display_declared=2

## Findings (laws)

- font_preload_missing_crossorigin @ L14: <link rel=preload as=font href="https://fonts.example.com/heading.woff2"> has no crossorigin attribute; the preload (no-cors) and the CSS fetch (cors) are different CORS modes, so the font downloads twice
- fontface_display_non_swap @ L28: @font-face for "Display Web" declares font-display: block; swap / optional / fallback show fallback text immediately instead of FOIT
- fontface_missing_font_display @ L21: @font-face for "Heading Web" declares no font-display; the UA default (auto) gives FOIT - invisible text until the font loads (up to ~3s)

## Advisories (rc-neutral)

- font_preload_missing_type @ L14: <link rel=preload as=font href="https://fonts.example.com/heading.woff2"> has no type attribute; add type="font/woff2" so the browser does not have to guess the media type

Verdict: 3 finding(s), 1 advisory(ies) - rc 1
