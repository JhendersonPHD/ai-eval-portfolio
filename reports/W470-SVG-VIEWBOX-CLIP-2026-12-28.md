# SVG viewBox clip audit

schema `l3-portfolio/svg-viewbox-clip/v1` · roots ['site'] · tol 0.5

| law | kind | count |
|---|---|---|
| C1 | error | 2 |
| C2 | error | 0 |
| C3 | error | 0 |
| A1 | advisory | 6 |
| A2 | advisory | 0 |

## census

- `clip_path_intentional`: 40
- `files`: 163
- `hidden_skipped`: 0
- `negative_extent`: 0
- `nested_svg`: 0
- `origin_nonzero`: 0
- `overflow_visible`: 0
- `parse_failed`: 0
- `primitives`: 3829
- `relative_or_unparseable`: 428
- `subtree_skipped`: 121
- `svg_roots`: 216
- `transform_unparseable`: 0
- `unparseable_path`: 7
- `unparseable_points`: 0
- `unreadable`: 0
- `use_skipped`: 991
- `viewbox_missing`: 4
- `viewbox_unparseable`: 0

## findings

- **A1** `h3-video-eval-walkthrough.html:149` <path> — curve control hull crosses the viewBox
- **A1** `h3-video-eval-walkthrough.html:150` <path> — curve control hull crosses the viewBox
- **A1** `h3-video-eval-walkthrough.html:157` <path> — curve control hull crosses the viewBox
- **A1** `h3-video-eval-walkthrough.html:158` <path> — curve control hull crosses the viewBox
- **A1** `h3-video-eval-walkthrough.html:165` <path> — curve control hull crosses the viewBox
- **A1** `h3-video-eval-walkthrough.html:166` <path> — curve control hull crosses the viewBox
- **C1** `viewport-hitbox-margin-card.html:104` <rect> — bbox [490.00,280.00,630.00,350.00] vs viewBox [0.0,0.0,560.0,420.0]
- **C1** `viewport-hitbox-margin-card.html:106` <rect> — bbox [175.00,-17.50,262.50,70.00] vs viewBox [0.0,0.0,560.0,420.0]
