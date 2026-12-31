# Print-stylesheet media-rule audit

- files: 3
- findings: 9 · advisories: 4 · read errors: 0

## Findings

| file | line | selector | kind | detail |
|---|---|---|---|---|
| `fixtures/print-media/defects.css` | 0 | `` | nav_not_hidden | print scope never sets display: none on a navigation selector |
| `fixtures/print-media/defects.css` | 28 | `p` | fragmentation_invalid | orphans: '0' is not a positive integer |
| `fixtures/print-media/defects.css` | 28 | `p` | fragmentation_invalid | widows: '-1' is not a positive integer |
| `fixtures/print-media/defects.css` | 29 | `q` | declaration_malformed | declaration 'orphans 3' has no property name |
| `fixtures/print-media/unbalanced.css` | 0 | `` | at_rule_unbalanced | braces do not balance, so the print scope cannot be delimited |
| `fixtures/print-media/unbalanced.css` | 1 | `` | at_rule_unbalanced | @media print block does not close |
| `fixtures/print-media/unbalanced.css` | 0 | `` | video_not_hidden | print scope never sets display: none on a video/player selector |
| `fixtures/print-media/unbalanced.css` | 0 | `` | orphans_missing | print scope declares no orphans; the initial value is 2 and an explicit guard is what survives a tall block |
| `fixtures/print-media/unbalanced.css` | 0 | `` | widows_missing | print scope declares no widows; the initial value is 2 and an explicit guard is what survives a tall block |

## Advisories

| file | line | selector | kind | detail |
|---|---|---|---|---|
| `fixtures/print-media/defects.css` | 0 | `` | print_scope_empty | 1 print-matching @media block(s) contain no declarations |
| `fixtures/print-media/defects.css` | 0 | `` | chrome_visibility_only | chrome is hidden with visibility: hidden, which still occupies its layout box and prints as blank space; use display: none |
| `fixtures/print-media/defects.css` | 2 | `.site-nav` | chrome_hidden_globally | chrome is hidden outside any @media block, so it is hidden on screen too; that does not satisfy the print laws |
| `fixtures/print-media/defects.css` | 0 | `` | legacy_page_break_alias | a heading guard uses the legacy page-break-after spelling; browsers alias it to break-after, but break-after is the documented property |

## Files

| file | media blocks | print blocks | print rules |
|---|---|---|---|
| `fixtures/print-media/clean.css` | 1 | 1 | 5 |
| `fixtures/print-media/defects.css` | 6 | 3 | 7 |
| `fixtures/print-media/unbalanced.css` | 1 | 1 | 2 |
