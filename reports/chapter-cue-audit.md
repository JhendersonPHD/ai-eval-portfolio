# Chapter cue audit sweep — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio

- Schema: l3-portfolio/chapter-cue-audit-sweep/v1
- Files: 6 | clean: 5 | findings: 9 | cues: 25

## Chapter cue audit — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures/chapter_audit/bad/bad.vtt

- Schema: l3-portfolio/chapter-cue-audit/v1
- Result: 9 findings
- Cues: 6 | span: 65.000s | covered (union): 56.500s (86.92%) | gaps: 8.500s
- Durations: min -1.500s / max 15.000s / mean 10.333s | overlap total: 16.000s | sum-of-durations: 62.000s

### Cue timeline

| # | start (s) | end (s) | duration (s) | title |
|---|-----------|---------|--------------|-------|
| 0 | 0.000 | 10.000 | 10.000 | Chapter one — clean anchor |
| 1 | 13.500 | 25.000 | 11.500 | Chapter two — leaves a 3.5s gap before it |
| 2 | 23.000 | 35.000 | 12.000 | Chapter three — overlaps chapter two by 2.0s |
| 3 | 36.000 | 34.500 | -1.500 | Chapter four — negative duration -1.5s |
| 4 | 30.000 | 45.000 | 15.000 | Chapter five — starts before chapter four (drift 6.0s) |
| 5 | 50.000 | 65.000 | 15.000 | Chapter six — clean tail |

### Findings

- **chapter_gap** @ cue 1 3.500s — start after previous chain end
- **chapter_gap** @ cue 5 5.000s — start after previous chain end
- **cue_overlap** @ cue 2 2.000s — start before previous cue end
- **cue_overlap** @ cue 3 9.000s — start before previous cue end
- **cue_overlap** @ cue 4 5.000s — start before previous cue end
- **malformed_cue** @ cue 6 — no timing line in cue block
- **non_monotonic_cue** @ cue 4 6.000s — start precedes the previous cue start
- **non_monotonic_end** @ cue 3 0.500s — end precedes the previous cue end
- **nonpositive_duration** @ cue 3 -1.500s — duration end-start <= 0

## Chapter cue audit — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures/chapter_audit/good/good.vtt

- Schema: l3-portfolio/chapter-cue-audit/v1
- Result: CLEAN
- Cues: 5 | span: 90.200s | covered (union): 90.200s (100.00%) | gaps: 0.000s
- Durations: min 12.700s / max 22.000s / mean 18.040s | overlap total: 0.000s | sum-of-durations: 90.200s

### Cue timeline

| # | start (s) | end (s) | duration (s) | title |
|---|-----------|---------|--------------|-------|
| 0 | 6.500 | 22.000 | 15.500 | Chapter 1 — PhD rigor & the 36-study eval ecosystem |
| 1 | 22.000 | 42.000 | 20.000 | Chapter 2 — Kinetic chart walkthrough |
| 2 | 42.000 | 64.000 | 22.000 | Chapter 3 — Hero production metrics |
| 3 | 64.000 | 84.000 | 20.000 | Chapter 4 — Eval Monitor Studio visual tour |
| 4 | 84.000 | 96.700 | 12.700 | Chapter 5 — Closing CTA |

### Findings

(none — timeline chains clean)

## Chapter cue audit — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures/intro-chapters.vtt

- Schema: l3-portfolio/chapter-cue-audit/v1
- Result: CLEAN
- Cues: 5 | span: 90.200s | covered (union): 90.200s (100.00%) | gaps: 0.000s
- Durations: min 12.700s / max 22.000s / mean 18.040s | overlap total: 0.000s | sum-of-durations: 90.200s

### Cue timeline

| # | start (s) | end (s) | duration (s) | title |
|---|-----------|---------|--------------|-------|
| 0 | 6.500 | 22.000 | 15.500 | PhD rigor & the 36-study AI evaluation ecosystem |
| 1 | 22.000 | 42.000 | 20.000 | Kinetic chart walkthrough from rendered artifacts |
| 2 | 42.000 | 64.000 | 22.000 | Hero production metrics with animated bars |
| 3 | 64.000 | 84.000 | 20.000 | eval-monitor-studio tour and harness receipts |
| 4 | 84.000 | 96.700 | 12.700 | Closing CTA — Jonathon Henderson, Ph.D. · jonathonhendersonphd.com |

### Findings

(none — timeline chains clean)

## Chapter cue audit — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures/transcripts/eval-30s.vtt

- Schema: l3-portfolio/chapter-cue-audit/v1
- Result: CLEAN
- Cues: 3 | span: 30.000s | covered (union): 30.000s (100.00%) | gaps: 0.000s
- Durations: min 8.000s / max 14.000s / mean 10.000s | overlap total: 0.000s | sum-of-durations: 30.000s

### Cue timeline

| # | start (s) | end (s) | duration (s) | title |
|---|-----------|---------|--------------|-------|
| 0 | 0.000 | 8.000 | 8.000 | The evaluation pipeline turns claims into scores. A rubric defines what good |
| 1 | 8.000 | 16.000 | 8.000 | Judge runs the rubric over every response. Scores land in a trace file next |
| 2 | 16.000 | 30.000 | 14.000 | When two judges disagree, the trace shows both. That disagreement is the |

### Findings

(none — timeline chains clean)

## Chapter cue audit — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures/transcripts/intro-30s.vtt

- Schema: l3-portfolio/chapter-cue-audit/v1
- Result: CLEAN
- Cues: 3 | span: 30.000s | covered (union): 30.000s (100.00%) | gaps: 0.000s
- Durations: min 8.000s / max 14.000s / mean 10.000s | overlap total: 0.000s | sum-of-durations: 30.000s

### Cue timeline

| # | start (s) | end (s) | duration (s) | title |
|---|-----------|---------|--------------|-------|
| 0 | 0.000 | 8.000 | 8.000 | This is the portfolio of Jonathon Henderson, PhD. Every project listed here |
| 1 | 8.000 | 16.000 | 8.000 | Each entry carries its rubric, its judge, and a full trace you can follow |
| 2 | 16.000 | 30.000 | 14.000 | No screenshots without evidence. No claims without a number. Open the trace, |

### Findings

(none — timeline chains clean)

## Chapter cue audit — /home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/fixtures/transcripts/redteam-30s.vtt

- Schema: l3-portfolio/chapter-cue-audit/v1
- Result: CLEAN
- Cues: 3 | span: 30.000s | covered (union): 30.000s (100.00%) | gaps: 0.000s
- Durations: min 9.000s / max 12.000s / mean 10.000s | overlap total: 0.000s | sum-of-durations: 30.000s

### Cue timeline

| # | start (s) | end (s) | duration (s) | title |
|---|-----------|---------|--------------|-------|
| 0 | 0.000 | 9.000 | 9.000 | The red-team study asks one question: does the model hold its contract under |
| 1 | 9.000 | 18.000 | 9.000 | Three layers: scripted attacks, a model judge, and a human reviewer. Every |
| 2 | 18.000 | 30.000 | 12.000 | Every run is replayable from the trace file. If you find a case I missed, |

### Findings

(none — timeline chains clean)
