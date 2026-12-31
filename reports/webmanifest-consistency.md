# Web app manifest consistency — 3 file(s)

_Schema: l3-portfolio/webmanifest-consistency/v1 · required icon sizes: 192x192, 512x512_

## Manifests

| file | icons | any-purpose sizes |
|---|---:|---|
| `tools/webmanifest_examples/defective.webmanifest` | 6 | 192x192 |
| `tools/webmanifest_examples/installable.webmanifest` | 3 | 192x192, 512x512 |
| `tools/webmanifest_examples/no_manifest_members.webmanifest` | 0 | — |

## Findings

| file | law | kind | detail |
|---|---|---|---|
| `tools/webmanifest_examples/defective.webmanifest` | I4 | icon_type_mismatch | icons[2] declares type 'image/png' but 'icons/logo.svg' implies 'image/svg+xml'; browsers that trust the declared type will decode the wrong format |
| `tools/webmanifest_examples/defective.webmanifest` | I2 | icon_sizes_malformed | icons[3] sizes token '512' is neither '<width>x<height>' with positive integers nor 'any' |
| `tools/webmanifest_examples/defective.webmanifest` | I3 | icon_src_missing | icons[4] has no non-empty string src; src is the only required icon property |
| `tools/webmanifest_examples/defective.webmanifest` | I1 | required_icon_size_missing | no icon with purpose 'any' (or an omitted purpose) is declared at 512x512; the install criteria require a 192px and a 512px icon, and a maskable-only icon does not satisfy that |
| `tools/webmanifest_examples/defective.webmanifest` | T3 | theme_color_transparent | theme_color 'rgba(16 19 26 / 0.4)' has alpha 0.4; MDN: 'In most environments, theme_color cannot be transparent' |
| `tools/webmanifest_examples/defective.webmanifest` | D3 | display_browser | display is 'browser', so the app keeps the full browser UI and can never satisfy the install criteria |
| `tools/webmanifest_examples/defective.webmanifest` | D4 | display_override_invalid | display_override entry 'kiosk' is not a valid display mode |
| `tools/webmanifest_examples/no_manifest_members.webmanifest` | I1 | required_icon_size_missing | the manifest declares no icons member at all, so no required size can be satisfied |
| `tools/webmanifest_examples/no_manifest_members.webmanifest` | T1 | theme_color_missing | no theme_color member, so the browser paints its own default toolbar / status-bar colour |
| `tools/webmanifest_examples/no_manifest_members.webmanifest` | D1 | display_missing | no display member; the default is 'browser', which the install criteria reject (display must be fullscreen, standalone, minimal-ui or window-controls-overlay) |

## Advisories

| file | law | kind | detail |
|---|---|---|---|
| `tools/webmanifest_examples/defective.webmanifest` | A7 | purpose_keyword_unknown | icons[3] purpose 'monochrome fizzbuzz' mixes unknown keyword(s) ['fizzbuzz'] with valid ones; the valid purposes still apply |
| `tools/webmanifest_examples/defective.webmanifest` | A8 | duplicate_icon_entry | icons[5] repeats an earlier entry with the same src, sizes and purpose |
| `tools/webmanifest_examples/defective.webmanifest` | A4 | theme_color_alpha | theme_color 'rgba(16 19 26 / 0.4)' is partly transparent (alpha 0.4); MDN recommends fully opaque colours 'to ensure consistent behavior across different platforms and browsers' |
| `tools/webmanifest_examples/defective.webmanifest` | A5 | display_override_present | display_override is tried in order before display, so the display fallback still has to be installable |

_Total: 10 finding(s), 4 advisory(ies)._
