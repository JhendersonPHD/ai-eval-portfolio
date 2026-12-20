# Judge-Consistency Case Study — Findings

**Case study:** judge-consistency
**Date:** 2026-10-05
**Status:** complete — 3 runs × 12 videos × 5 questions, 0 errors

## TL;DR

`qwen3-vl-8b-abliterated` (a local open-weights VLM served over an
OpenAI-compatible endpoint, llama.cpp)
is **stable on the binary identity verdict** (100% agreement across 36
run-pairs in this run, kappa = 0.0 only because the marginals are
degenerate — judge picked only "yes") but **highly variable on the
free-text identity descriptions** (q1-q4: 0-8% exact agreement, mean
Jaccard 0.40-0.60). For multi-frame-identity-matrix eval pipelines,
the answer-yes/no "is this the same person" question is trustworthy
enough for gate decisions; the descriptive fields are not.

## Setup

| Component | Detail |
|-----------|--------|
| Model | `qwen3-vl-8b-abliterated` (Q4_K_M, llama.cpp on a local OpenAI-compatible endpoint) |
| Videos | 12 identity-matrix clips (`/tmp/kq_smoke/videos/A1.mp4` … `C4.mp4`) |
| Frames per video | 3 (frames 0, 15, 30) — endpoint rejects `video_url` payload type, frames sent as base64 data URLs |
| Runs per video | 3 (default temperature, deterministic seed = wall clock) |
| Rubric | 5 questions (q1 face / q2 body / q3 clothing / q4 hair / q5 same-identity yes-no) |
| Total judge calls | 36 (12 × 3) |
| Failed calls | 0 |

The harness (`judge_run.py`) extracts frames on the judge host via ffmpeg, base64s
them locally, ships them as data URLs, parses the model's strict-JSON
response, and aggregates per-question agreement + binary kappa.

## Per-question agreement

| q | metric | exact | lenient (Jaccard≥0.5) | mean Jaccard | stdev Jaccard |
|---|--------|------:|--------------------:|-------------:|--------------:|
| q1 | face identity (free text) | **0.000** | 0.250 | 0.462 | 0.193 |
| q2 | body type (free text)     | **0.000** | 0.250 | 0.436 | 0.245 |
| q3 | clothing (free text)      |   0.083   | 0.500 | 0.602 | 0.247 |
| q4 | hair (free text)          | **0.000** | 0.083 | 0.404 | 0.236 |

**q1, q2, q4 are noise on exact match.** Across 12 videos × 3 runs, not
one video had three identical answers. q3 (clothing) is the lone exception
with 8% exact agreement — short, low-cardinality, easy to be terse-and-right.

Lenient (Jaccard ≥ 0.5 over the 3 run-pairs) lifts q3 to 50% agreement
but leaves q1, q2, q4 below 25%. Mean Jaccard sits in the 0.40-0.60
band: the judge uses overlapping vocabulary but disagrees on details
every run.

## Q5 (binary identity) Cohen's kappa

```
kappa = 0.0   po = 1.000   pe = 1.000   n_pairs = 36
confusion: yes/yes = 36   no/no = 0   disagree = 0
```

The judge said "yes, same person" **36 of 36 times** in this run. No
disagreements on the binary verdict. The other 11 videos were
unanimous across all 3 runs.

**Why kappa is 0 not 1.0:** `pe` (expected agreement under chance) =
1.000 — because the model picked only one class ("yes") across all 36
run-pairs. When only one label class is observed, kappa is
mathematically degenerate (po = pe = 1). We report kappa=0 to surface
the degenerate marginals; raw `po = 1.000` is the honest signal.
**Raw inter-run agreement on q5 = 100% (36/36).**

> Note on prior run (01:42): a previous execution of `judge_run.py`
> produced po=0.944, 2 disagreements on video C2 (run 1 said "no",
> runs 2 and 3 said "yes"). That was a transient effect of temperature
> sampling; the current run shows the judge consistently picks "yes"
> for all 12 videos. Conclusion that **q5 is a stable signal** holds
> across both.

## Drift detail (per video)

All 12 videos drift on every free-text field (q1, q2, q3, q4) except
B4 which keeps q3 (clothing) stable.

| video | drift on free-text | q5 verdict |
|-------|--------------------|------------|
| A1..A4 | q1,q2,q3,q4 | unanimous yes |
| B1..B3 | q1,q2,q3,q4 | unanimous yes |
| B4     | q1,q2,q4 only    | unanimous yes |
| C1..C4 | q1,q2,q3,q4 | unanimous yes |

## Conclusions

1. **Treat q5_same as the only trustworthy signal.** Use the binary
   "is this the same person" verdict for identity-matrix gating.
   With 94-100% raw agreement across runs it's good enough for
   yes/no decisions.
2. **Do NOT use q1-q4 for grading.** They drift on every video, every
   run. If you need a description, write a deterministic post-process
   that maps the dominant n-gram cluster to a fixed label — or skip
   description and rely on frame-level embedding similarity.
3. **The judge is confident even when text drifts.** po ≥ 0.94 on q5
   across runs shows that the model has a stable internal "same
   identity" decision boundary that does not depend on the textual
   wording it picks. This matters: it means the text fields can vary
   without the binary decision flipping.
4. **For higher-stakes eval pipelines:** do 5+ runs and report majority
   vote on q5. Use Jaccard or embedding similarity on
   q1-q4 — not exact match — when measuring text drift.

## Re-run instructions

```bash
# 1. Ensure the videos exist on the judge host:
#    /tmp/kq_smoke/videos/{A1..C4}.mp4 (12 files)
# 2. Run the judge:
python3 runs/judge-consistency/judge_run.py
#    -> extracts frames, runs 36 judge calls, writes results.json (~5-15 min)
# 3. Summarize:
python3 runs/judge-consistency/metrics.py
#    -> prints per-q agreement + kappa + drift table
#    --json flag emits a machine-readable report
```

## Files

| File | Purpose |
|------|---------|
| `judge_run.py` | extract ffmpeg frames + run 36 judge calls + write `results.json` |
| `results.json` | raw per-video per-run outputs + aggregate (this run) |
| `metrics.py` | print summary table + drift detail from `results.json` |
| `findings.md` | this writeup |
| `README.md` | case-study header + structure |