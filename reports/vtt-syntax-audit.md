# WebVTT syntax audit

- files: 2 · cues: 8
- limits: 42 chars/line · 2 lines · gap >= 40 ms · duration 1000-7000 ms · <= 17.0 cps
- findings: 15 · advisories: 4

## Findings

| file | line | kind | detail |
|---|---|---|---|
| `fixtures/vtt-syntax/defects.vtt` | 1 | header_not_separated | header text 'X' is not separated by a space or tab |
| `fixtures/vtt-syntax/defects.vtt` | 2 | header_text_arrow | header text 'Kind: captions a --> b' contains '-->' |
| `fixtures/vtt-syntax/defects.vtt` | 5 | line_too_long | 74 characters exceed the 42-char limit |
| `fixtures/vtt-syntax/defects.vtt` | 7 | block_after_cue | STYLE block appears after the first cue |
| `fixtures/vtt-syntax/defects.vtt` | 7 | style_not_first_line | style block first line is 'STYLE ::cue { color: red; }', not 'STYLE' |
| `fixtures/vtt-syntax/defects.vtt` | 9 | block_after_cue | STYLE block appears after the first cue |
| `fixtures/vtt-syntax/defects.vtt` | 9 | style_unbalanced | 1 '{' vs 0 '}' — a blank line inside the style sheet would split the block here |
| `fixtures/vtt-syntax/defects.vtt` | 10 | arrow_in_style | '-->' inside a STYLE block |
| `fixtures/vtt-syntax/defects.vtt` | 12 | cue_overlap | starts at 00:00:07.000 before previous cue ended (8000 ms, line 4) |
| `fixtures/vtt-syntax/defects.vtt` | 12 | end_not_after_start | end 00:00:07.000 is not after start 00:00:07.000 |
| `fixtures/vtt-syntax/defects.vtt` | 16 | cue_empty_payload | cue has timings but no payload text |
| `fixtures/vtt-syntax/defects.vtt` | 18 | too_many_lines | 3 payload lines exceed the 2-line limit |
| `fixtures/vtt-syntax/defects.vtt` | 19 | cue_overlap | starts at 00:00:19.000 before previous cue ended (22000 ms, line 16) |
| `fixtures/vtt-syntax/defects.vtt` | 19 | start_not_monotonic | start 00:00:19.000 precedes previous start 20000 ms (line 16) |
| `fixtures/vtt-syntax/defects.vtt` | 25 | gap_too_small | gap of 20 ms is under 40 ms |

## Advisories

| file | line | kind | detail |
|---|---|---|---|
| `fixtures/vtt-syntax/defects.vtt` | 4 | cue_too_long | duration 8000 ms over 7000 ms |
| `fixtures/vtt-syntax/defects.vtt` | 18 | duplicate_identifier | identifier 'dup' already used at line 15 (legal per spec; ::cue(#id) targets the first match) |
| `fixtures/vtt-syntax/defects.vtt` | 19 | setting_repeated | cue setting 'line' used more than once |
| `fixtures/vtt-syntax/defects.vtt` | 19 | setting_unknown | cue setting 'colour' is not one of ['align', 'line', 'position', 'region', 'size', 'vertical'] |

## Files

| file | cues | blocks | header |
|---|---|---|---|
| `fixtures/vtt-syntax/clean.vtt` | 3 | 5 | `WEBVTT` |
| `fixtures/vtt-syntax/defects.vtt` | 5 | 7 | `WEBVTTX` |
