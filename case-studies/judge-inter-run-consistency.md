# Case Study 7 — Can Your Judge Make the Same Call Twice? Measuring LLM-Judge Inter-Run Consistency

**Audience:** AI Evaluation Engineer / LLM-as-Judge / ML Platform hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-01
**Repo path:** `case-studies/judge-inter-run-consistency.md`
**Artifact path:** `runs/judge-consistency/` — `judge_run.py`, `metrics.py`, `results.json`, `findings.md`

> **Sanitization note:** the judge model is named by family (`qwen3-vl-8b-abliterated`, a local
> open-weights VLM). Video identifiers are `A1`–`C4` (a 3×4 identity matrix: 4 reference
> characters × 3 videos each). No hostnames, no absolute paths, and no media bytes are published.

---

## Context — what skill does this demonstrate?

The first interview question for anyone who will own an LLM-as-judge pipeline is usually:

> *"Can the judge you've chosen make a stable call about a single example, more than once?"*

It is a hard question because the answer is rarely "yes" and is almost never all-or-nothing.
Most portfolios that claim "I built an eval pipeline" never measured it. This study measures it
directly — and the finding is a **negative result that is worth more than a positive one**:

- the judge is **noise on four free-text fields** (0% exact agreement, per video), and
- the one field that looks *perfect* (`po = 1.000`) is **degenerate** — the judge answered
  "yes, same person" to **every** comparison, including all 48 cross-character pairs it should
  have rejected.

So the study's real output is a **method**, not a number: *a stability metric computed on a
degenerate classifier is not evidence of a usable gate.* Any eval team that wires up a judge on
inter-run agreement alone can ship an always-yes judge and never know.

The skills on display:

- **Designing a judge-consistency experiment** — same inputs, repeated runs, paired comparison.
- **Checking whether a metric can discriminate at all.** `kappa = 0.0` here does not mean "the
  judge is useless"; it means *this agreement number cannot tell a good judge from an always-yes
  one.* Knowing the difference between `kappa = 0.0` and `po = 1.000` is the whole point.
- **Running the discrimination check the metric implies** — feeding the judge pairs it should
  reject, and reporting that it never rejects anything.
- **Free-text vs. binary judgment.** A model that cannot describe a face consistently can still
  reliably say *yes* — to everything.
- **Reporting a null result honestly**, including about the metric that looked like a win.

---

## Methodology — what was done, why this approach?

| Component | Detail |
|-----------|--------|
| Judge | `qwen3-vl-8b-abliterated` — a local open-weights VLM (Q4_K_M), served over an OpenAI-compatible endpoint |
| Inputs | 12 clips in a 3×4 identity matrix: 4 reference characters × 3 videos each |
| Frames per clip | 3 (frames 0, 15, 30), shipped as base64 data URLs — **the endpoint rejects a `video_url` payload** |
| Runs per clip | 3, at default temperature, seed = wall clock (so the runs are genuinely independent) |
| Rubric | 5 questions — q1 face, q2 body/build, q3 clothing, q4 hair (all **free text**), q5 same-identity (**yes/no**) |
| Judge calls | **36** (12 clips × 3 runs) |
| Failed calls | **0** |

**Why three runs and not two.** A pair can agree while the third run disagrees. With three runs you
can distinguish "this judge is stable" from "this pair got lucky", and you can report a per-video
metric (did all three runs agree?) alongside a per-pair metric (did each pair agree?). **Both are in
the results, and they are not the same number** — the table below states which is which, because
conflating them is how a consistency number becomes a misleading one.

**Why frames instead of video.** The first attempt sent a `video_url`; the endpoint rejected the
payload type. Rather than switch tools, the harness was changed to extract 3 frames per clip and
ship them as data URLs. That constraint is now part of the method.

---

## Artifact — paths to data, code, weights, output

| File | Bytes | What it holds |
|------|------:|---------------|
| `runs/judge-consistency/judge_run.py` | ~8.3 KB | The harness: frame extraction, base64 encoding, strict-JSON parsing, aggregation |
| `runs/judge-consistency/metrics.py` | ~6.5 KB | The agreement metrics: exact match, Jaccard, Cohen's kappa, the confusion matrix |
| `runs/judge-consistency/results.json` | ~49.6 KB | The raw evidence: **every per-video, per-run, per-question answer**, the aggregate block, and the kappa confusion |
| `runs/judge-consistency/discrimination_check.py` | ~5.2 KB | **The discrimination check the agreement metric implies** — computes, from the same raw data, whether the judge rejects the pairs it should reject |
| `runs/judge-consistency/findings.md` | ~5.8 KB | The interpretation, written before this case study existed |

Every number in this case study is recomputed from `results.json` — nothing is typed in by hand —
and the discrimination check is a script in the repo, not a claim.

---

## Results — table of metrics, raw numbers

### Table 1 — Free-text fields (q1–q4)

| Question | Field | Exact, per-video | Exact, per-pair | Lenient (J≥0.5) | Mean Jaccard | Stdev Jaccard | Videos with drift |
|---------:|-------|----------------:|----------------:|-----------------:|-------------:|--------------:|------------------:|
| q1 | face identity | **0.000** | 0.028 | 0.500 | 0.462 | 0.196 | 12 / 12 |
| q2 | body / build | **0.000** | 0.056 | 0.333 | 0.436 | 0.249 | 12 / 12 |
| q3 | clothing | **0.083** | 0.194 | 0.694 | 0.602 | 0.251 | 11 / 12 |
| q4 | hair | **0.000** | 0.028 | 0.306 | 0.404 | 0.239 | 12 / 12 |

**"Exact, per-video"** = the share of clips where **all three** runs produced an identical answer
(this is the metric `results.json` stores). **"Exact, per-pair"** = the share of the 36 run-*pairs*
that were identical — higher, because a pair can match while the third run differs. **Both are
reported because they answer different questions**, and picking one without saying which is how a
consistency claim becomes unfalsifiable.

**Reading the table.** q1, q2 and q4 are noise on exact match: **no clip produced three identical
answers on any of them.** q3 (clothing) is the lone exception — short, low-cardinality, easy to be
terse-and-right — and even it is only 19% stable per pair. Lenient matching (Jaccard ≥ 0.5 over
word sets) lifts the numbers into the 0.30–0.69 band, which is the real shape of it: the judge uses
**overlapping vocabulary but disagrees on the details every single run.**

### Table 2 — The binary field (q5, same identity)

```
kappa = 0.0   po = 1.000   pe = 1.000   n_pairs = 36
confusion:  yes/yes = 36    no/no = 0    disagree = 0
```

**The judge answered "yes, same person" in 36 of 36 comparisons — including every
cross-character pair.**

### Table 3 — The discrimination check (computed, not asserted)

`runs/judge-consistency/discrimination_check.py` asks the question the agreement
number implies: **can this judge tell characters apart?**

```
the clips:                       12
the same-character pairs:        18
the cross-character pairs:       48
the stability, same-char pairs:  54/54
the stability, cross-char pairs: 144/144
the cross pairs REJECTED:        0/48  (0.0)
the same pairs rejected:         0/18  (0.0)
VERDICT: DEGENERATE - the judge rejects NOTHING, including the 48
         cross-character pairs it should reject. Its agreement number is
         uninformative.
```

**Note that the stability is perfect on BOTH pair classes — 54/54 and 144/144 —
and that is exactly the problem.** The judge agrees with itself about
same-character pairs and about cross-character pairs *equally well*, because
it says "yes" to everything. **An agreement metric that cannot separate the two
classes is not measuring the thing it claims to measure.**

---

## Lessons — what worked, what didn't

**1. `po = 1.000` here is NOT a win, and saying so is the finding.**
The most tempting reading of Table 2 is "the judge is perfectly stable on identity, so use it as a
gate". **That reading is wrong, and the raw data says why.** The 12 clips form a **3×4 identity
matrix** — three reference characters (A, B, C) × four videos each. A discriminating judge must
answer "no" for the **48 cross-character pairs**. This judge answered **"yes" to all of them**.

So the judge is a **degenerate always-yes classifier** on this task. `po = 1.000` measures that it
reliably repeats itself, and nothing more — it does not measure that it can tell characters apart.
**A stability metric computed on a degenerate classifier is not evidence of a usable gate**, and
publishing it without that caveat would be the single most misleading thing this case study could
do.

**2. `kappa = 0.0` is the signal that says "this metric is degenerate" — and it must be read as
such, not as a score.**
Cohen's kappa is `(po − pe) / (1 − pe)`. When the judge picks one class for every case, `pe`
collapses to 1.0, the denominator becomes 0, and kappa is 0 **no matter how perfect the agreement
is**. So `kappa = 0.0` here does not mean "the judge is useless" — it means **"this agreement
number cannot distinguish a good judge from an always-yes judge."** The artifact's own note says it:
*"raw `po = 1.000` is the honest signal"* — and the honest reading of that signal is *"it always
says yes"*, not *"it is reliable"*.

**The methodological lesson is the transferable part: a stability metric must be paired with a
discrimination check.** Run the same judge against pairs it *should* reject. If it never rejects
anything, its agreement is uninformative — and no amount of run-pairs will reveal that.

**3. Free-text identity fields are unusable as gates.** Across 36 comparisons the judge could not
describe the same face the same way twice. Unlike the binary field, this result is *not* degenerate:
there are genuine disagreements to measure. **The operational consequence is concrete: never gate on
a descriptive field from this model.**

**4. Agreement is not accuracy — and this study is about agreement, not accuracy.**
It measures whether the judge is *stable*, not whether it is *right*. The q5 result is the proof
that those are different: the judge is perfectly stable and uninformative at the same time.

**5. Report the metric you actually computed.**
The two exact-match columns differ (0.000 vs 0.028 on q1) because they answer different
questions. Publishing one without saying which is how a number becomes a headline.

**6. The null result is the finding.**
"Three of four fields are noise, and the one field that looked perfect is degenerate" is a more
useful thing to hand an eval team than a single agreement percentage — because it says what to do
next: **do not gate on the descriptive fields, and do not trust the binary field until a judge is
run against pairs it should reject.**

---

## Reproduce

```bash
cd runs/judge-consistency

# 1. the agreement metrics (Table 1 and Table 2)
python3 metrics.py

# 2. the discrimination check (Table 3) - the part that changes the conclusion
python3 discrimination_check.py

# 3. re-run the study itself (extracts frames, calls the judge 36x, rewrites
#    results.json). The judge host, endpoint, model and media directories are
#    environment-configurable - see the header of judge_run.py.
python3 judge_run.py
```

`results.json` → `aggregate.per_question` and `aggregate.kappa_q5` carry the figures above; the
raw per-run answers are in `per_video`; the pair classes are the leading character of the clip id
(A, B, C = the three reference characters; the digit = the video).

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 03 — Judge Calibration & Degeneracy Guard Runbook](../docs/templates/03-judge-calibration-and-degeneracy-gate.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 3 — Human + LLM-as-a-Judge Calibration](../docs/onsite-enterprise-ai-eval-practice.md#part-3-judge-calibration)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
