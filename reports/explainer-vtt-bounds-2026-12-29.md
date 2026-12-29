# Explainer VTT bounds audit — `explainer_vtt_bounds_cli.py`

Schema `l3-portfolio/explainer-vtt-bounds/v1` · root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio` · bound none (budget-only mode) · budget 30.0s · max-cps 17.0 · files 12 · cues 40 · errors 35 · advisories 9

| law | severity | file | line | detail |
|---|---|---|---|---|
| B3 | ERROR | fixtures/chapter_audit/bad/bad.vtt | 0 | track ends 65.000s past budget 30.0s by 35.000s |
| R2 | ERROR | fixtures/chapter_audit/bad/bad.vtt | 9 | rendered line 44 chars > max-line-chars 42 |
| X2 | ADVISORY | fixtures/chapter_audit/bad/bad.vtt | 9 | cues overlap 2.000s; stacked 85 chars over union 21.500s = 4.0 cps readable |
| R4 | ERROR | fixtures/chapter_audit/bad/bad.vtt | 12 | cue window -1.500s < min-cue-s 0.500s: unreadable flash |
| R2 | ERROR | fixtures/chapter_audit/bad/bad.vtt | 15 | rendered line 54 chars > max-line-chars 42 |
| X2 | ADVISORY | fixtures/chapter_audit/bad/bad.vtt | 15 | cues overlap 5.000s; stacked 92 chars over union 15.000s = 6.1 cps readable |
| B3 | ERROR | fixtures/chapter_audit/good/good.vtt | 0 | track ends 96.700s past budget 30.0s by 66.700s |
| R2 | ERROR | fixtures/chapter_audit/good/good.vtt | 3 | rendered line 51 chars > max-line-chars 42 |
| H1 | ADVISORY | fixtures/chapter_audit/good/good.vtt | 3 | first cue starts 6.500s > max-head-gap-s 1.0s |
| R2 | ERROR | fixtures/chapter_audit/good/good.vtt | 12 | rendered line 43 chars > max-line-chars 42 |
| B3 | ERROR | fixtures/intro-chapters.vtt | 0 | track ends 96.700s past budget 30.0s by 66.700s |
| R2 | ERROR | fixtures/intro-chapters.vtt | 4 | rendered line 48 chars > max-line-chars 42 |
| H1 | ADVISORY | fixtures/intro-chapters.vtt | 4 | first cue starts 6.500s > max-head-gap-s 1.0s |
| R2 | ERROR | fixtures/intro-chapters.vtt | 8 | rendered line 49 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/intro-chapters.vtt | 16 | rendered line 45 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/intro-chapters.vtt | 20 | rendered line 66 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/eval-30s.vtt | 3 | rendered line 76 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/eval-30s.vtt | 3 | 110 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/eval-30s.vtt | 7 | rendered line 75 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/eval-30s.vtt | 7 | 117 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/eval-30s.vtt | 11 | rendered line 72 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/eval-30s.vtt | 11 | 137 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/intro-30s.vtt | 3 | rendered line 75 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/intro-30s.vtt | 3 | 105 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/intro-30s.vtt | 7 | rendered line 73 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/intro-30s.vtt | 7 | 87 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/intro-30s.vtt | 11 | rendered line 76 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/intro-30s.vtt | 11 | 118 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/redteam-30s.vtt | 3 | rendered line 76 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/redteam-30s.vtt | 3 | 98 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/redteam-30s.vtt | 7 | rendered line 74 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/redteam-30s.vtt | 7 | 103 stripped chars exceed the 84-char wrap budget (2×42) |
| R2 | ERROR | fixtures/transcripts/redteam-30s.vtt | 11 | rendered line 73 chars > max-line-chars 42 |
| R2 | ERROR | fixtures/transcripts/redteam-30s.vtt | 11 | 123 stripped chars exceed the 84-char wrap budget (2×42) |
| F3 | ERROR | fixtures/vtt-syntax/defects.vtt | 2 | unparseable timing line |
| R2 | ERROR | fixtures/vtt-syntax/defects.vtt | 4 | rendered line 74 chars > max-line-chars 42 |
| R4 | ERROR | fixtures/vtt-syntax/defects.vtt | 12 | cue window 0.000s < min-cue-s 0.500s: unreadable flash |
| X2 | ADVISORY | fixtures/vtt-syntax/defects.vtt | 12 | cues overlap 1.000s; stacked 101 chars over union 8.000s = 12.6 cps readable |
| G1 | ADVISORY | fixtures/vtt-syntax/defects.vtt | 16 | blank gap 12.000s > max-gap-s 5.0s |
| R2 | ERROR | fixtures/vtt-syntax/defects.vtt | 19 | 3 explicit payload lines > max-lines 2 |
| X2 | ADVISORY | fixtures/vtt-syntax/defects.vtt | 19 | cues overlap 3.000s; stacked 28 chars over union 3.000s = 9.3 cps readable |
| X2 | ADVISORY | fixtures/vtt-syntax/defects.vtt | 25 | cues overlap 0.980s; stacked 57 chars over union 4.000s = 14.2 cps readable |
| F2 | ERROR | runs/caption-sync/caption-sync-v1/bad-arrow.vtt | 0 | zero cues |
| H1 | ADVISORY | runs/caption-sync/caption-sync-v1/head-gap.vtt | 3 | first cue starts 4.500s > max-head-gap-s 1.0s |

## Per-file census

- `fixtures/chapter_audit/bad/bad.vtt`: 6/6 cues, ends 65.0s
- `fixtures/chapter_audit/good/good.vtt`: 5/5 cues, ends 96.7s
- `fixtures/intro-chapters.vtt`: 5/5 cues, ends 96.7s
- `fixtures/transcripts/eval-30s.vtt`: 3/3 cues, ends 30.0s
- `fixtures/transcripts/intro-30s.vtt`: 3/3 cues, ends 30.0s
- `fixtures/transcripts/redteam-30s.vtt`: 3/3 cues, ends 30.0s
- `fixtures/vtt-syntax/clean.vtt`: 3/3 cues, ends 10.4s
- `fixtures/vtt-syntax/defects.vtt`: 5/6 cues, ends 23.0s
- `runs/caption-sync/caption-sync-v1/bad-arrow.vtt`: 0/0 cues
- `runs/caption-sync/caption-sync-v1/clean.vtt`: 3/3 cues, ends 7.5s
- `runs/caption-sync/caption-sync-v1/head-gap.vtt`: 2/2 cues, ends 12.0s
- `runs/caption-sync/caption-sync-v1/words.vtt`: 2/2 cues, ends 8.0s
