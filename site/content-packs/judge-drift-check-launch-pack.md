# Launch Content Pack: `judge-drift-check` (`v0.3.0`)

**Cadence Slot:** Roadmap Days 21–30 (`2026-12-23` draft — **0 external posts published**, owner-gated)  
**Package Path:** `l3-portfolio/oss-tools/judge-drift-check/`  
**H3 Storyboard Source:** `l3-portfolio/oss-tools/judge-drift-check/docs/H3_CLIP_STORYBOARD.md`  
**Verified Local Test Suite:** `63 passed in 0.07s` (stdlib-only Python >= 3.9, MIT, zero runtime dependencies)  
**Strict L3 SFW Air-Gap:** Verified 100% SFW · 0 credentials · 0 private LAN IPs · 0 internal hostnames

---

## Part 1 — Long-Form Technical Tutorial

### Your LLM Judge Flipped 36.4% of Its Verdicts When We Swapped A and B

Most LLM evaluation pipelines spend weeks tuning prompts, rubrics, and test sets—and then hand final grading to an uncalibrated LLM-as-a-judge without checking whether the judge agrees with itself.

That assumption breaks fast in production. Classic and recent empirical studies—from MT-Bench (`https://arxiv.org/abs/2306.05685`) and the 2026 *Survey on LLM-as-a-Judge* (`https://www.sciencedirect.com/science/article/pii/S2666675825004564`) to live 2026 judge-bias and calibration audits (`https://auraone.ai/resources/blog/empirical-llm-judge-bias-and-iaa-study-judge-bench-iaa-kit`, `https://futureagi.com/blog/llm-as-judge-best-practices-2026/`, `https://formation.dev/blog/llm-judge-calibration-evaluation-drift`, and the IJCNLP 2025 positional-bias study summarized at `https://www.splunk.com/en_us/blog/learn/llm-judge-vs-human-evaluation.html`)—consistently expose four quiet failure modes:

1. **Position Bias (Order Flips):** Present the exact same pair of answers in reverse order (`B` before `A`), and the judge picks the opposite winner.
2. **Verbosity Bias:** A rater systematically rewards longer, padded responses over concise, accurate ones.
3. **Sub-Chance Inter-Rater Reliability & Wide Uncertainty:** Panel Krippendorff's alpha drops below the `0.667` tentative threshold (or its bootstrap 95% confidence interval straddles `0.667`), meaning human and model raters agree barely better than random chance.
4. **Checkpoint & Rubric Drift:** Updating a judge prompt or switching how ties and presentation orders collapse into canonical labels shifts alpha so drastically that historical eval scores are no longer comparable.

To turn all of these into a deterministic, offline CI gate—with zero third-party packages and zero extra judge API calls—I built **`judge-drift-check`** (`v0.3.0`): a pure-stdlib Python CLI that audits pairwise judgment logs, computes six reliability and bias metrics, runs seeded percentile bootstrap 95% CIs, exits with CI-ready codes (`0`/`1`/`2`/`64`), and writes one self-contained, zero-CDN interactive HTML report plus a deterministic JSON twin.

---

### 1. Install & 10-Second Verified Walkthrough

```bash
pip install -e .        # or once on PyPI: uv tool install judge-drift-check
judge-drift-check --version
judge-drift-check --fixture --out report.html --json-out summary.json
```

Running on the bundled 6-item, 3-rater, 43-judgment demo fixture (`v0.3.0`) prints this exact verified summary and exits with **`rc = 2`** (`block`):

```text
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 204 | report report.html
```

Adding deterministic seeded percentile bootstrap 95% CIs (`--bootstrap 200`, default seed `20261223`) adds `BOOT-001` (`warn`, `+10` to the severity score) and prints:

```text
BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214 | report report.html
```

Exit codes are built for CI gates:

| Exit Code | Decision | Meaning |
|---:|---|---|
| `0` | `pass` | Zero `block` or `warn` drift signals |
| `1` | `warn` | One or more `warn` signals, zero `block` signals |
| `2` | `block` | At least one `block` signal (`POS-001`, `REL-001`, `VERB-001`, `CAL-001`, `RUB-001`) |
| `64` | `usage` | Bad flags, negative `--bootstrap`, malformed JSON, unknown `item_id`, or invalid enum |

Note how `score` works: it is a **severity tally** (`40 * blocks + 10 * warns + flips`), not a 0–100 quality grade. With `5` blocks, `1` warn, and `4` flips on the bootstrapped fixture: `40(5) + 10(1) + 4 = 214`.

---

### 2. Anatomy of the Six Live Signals (`summary.json`)

Every number below comes directly from the verified `judge-drift-check --fixture --bootstrap 200` run (`14,226 B` zero-CDN HTML, `6,536 B` JSON):

| Signal | Severity | Verified Measurement | Law Triggered |
|---|---|---|---|
| `POS-001` | `block` | `4 / 11` swap pairs flipped (`36.4%`) | Flip rate `> 25%` (`> 10%` warns via `POS-002`) |
| `REL-001` | `block` | Pooled Krippendorff `alpha = 0.421` (`unreliable`) | `alpha < 0.667` (`< 0.80` warns via `REL-002`) |
| `VERB-001` | `block` | `human-marco` chose the longer answer `7 / 7` times (`100%`) | `>= 80%` over `>= 5` non-tie judgments (`>= 65%` / `>= 3` warns) |
| `CAL-001` | `block` | `baseline` `alpha = -0.159` -> `run-2` `alpha = 1.000` (`Δ = +1.159`) | `|Δalpha| >= 0.30` across checkpoints (`>= 0.15` warns) |
| `RUB-001` | `block` | `drop-ties` policy moves `alpha` to `-0.500` (`Δ = -0.921`) | `|Δalpha| >= 0.25` or reliability band shift (`>= 0.10` warns) |
| `BOOT-001` | `warn` | Alpha 95% CI `[-0.250, 1.000]` (200 resamples, seed `20261223`) | CI straddles the `0.667` tentative threshold |

#### Pairwise Agreement & Rubric-Swap Sensitivity (`v0.3.0`)

A single pooled alpha can hide *which* rater broke agreement. `judge-drift-check` computes both **Cohen's kappa** (each rater's own marginals) and **pairwise Krippendorff alpha** (pooled marginals) for every pair sharing `>= 2` items:

| Rater Pair | Shared Items | Pairwise Alpha | Cohen's Kappa | Reading |
|---|---:|---:|---:|---|
| `human-marco` × `judge-alpha` | 5 | `0.727` | `0.706` | Tentative agreement |
| `judge-alpha` × `judge-beta` | 5 | `0.379` | `0.333` | Weak judge-to-judge agreement |
| `human-marco` × `judge-beta` | 6 | `0.250` | `0.250` | Primary disagreement culprit |

And the **rubric-swap table** checks whether canonical-label resolution itself distorts the headline number:

| Canonical-Label Policy | Pairable Items | Alpha | Δ vs `ab-order` | Band |
|---|---:|---:|---:|---|
| `ab-order` *(default)* | 6 | `0.421` | `—` | `unreliable` |
| `ba-order` | 6 | `0.430` | `+0.010` | `unreliable` |
| `file-order` | 6 | `-0.159` | `-0.579` | `unreliable` |
| `drop-ties` | 5 | `-0.500` | `-0.921` | `unreliable` |

#### Second Bundled Panel (`tutor_panel.json`)

Running on the bundled 3-rater education panel (`judge-lincoln`, `judge-lucas`, `parent-dana`; 6 items, 30 judgments, 12 swap pairs) demonstrates a subtler failure where position bias is only a warning (`16.7%`, `POS-002`) and verbosity is mild (`judge-lucas` `70%`, `VERB-002`), yet panel reliability still fails (`alpha = 0.296`, `REL-001`):

```text
BLOCK: 12 swap pairs, 2 flips (16.7%), alpha 0.296 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.287, rubric max-delta 0.230, verbosity signals 1 | score 82 | report tutor.html
```

---

### 3. Canonical Input Contract (`judge-drift-check/judgments-1`)

Every judgment records the **canonical** answer (`response_a`, `response_b`, or `tie`) alongside which answer was shown first (`presented_first`). That makes swap detection a deterministic equality check with zero string-parsing fragility:

```json
{
  "items": [
    {"id": "q01", "prompt": "...", "response_a": "...", "response_b": "..."}
  ],
  "judgments": [
    {"item_id": "q01", "rater": "judge-alpha", "presented_first": "response_a", "choice": "response_b", "checkpoint": "run-2"},
    {"item_id": "q01", "rater": "judge-alpha", "presented_first": "response_b", "choice": "response_a", "checkpoint": "run-2"}
  ]
}
```

Duplicate presentation orders resolve first-occurrence-wins, single-rater items are excluded from alpha rather than crashing, and bad schemas exit `64` cleanly.

---

### 4. Drop-In CI Gate, Offline HTML Report & Python API

```yaml
# .github/workflows/judge-drift-gate.yml
- name: Audit LLM judge panel before trusting eval scores
  run: |
    pip install judge-drift-check
    judge-drift-check evals/judgments.json \
      --bootstrap 500 \
      --out artifacts/judge-drift-report.html \
      --json-out artifacts/judge-drift-summary.json
```

`--out report.html` generates ONE self-contained file (`13,997 B` without bootstrap; `14,226 B` with `--bootstrap 200`) with **zero `<link>` tags, zero CDN scripts, and zero analytics**—containing three inline SVG charts (position bias per rater, verbosity longer-win bars with 35%/65%/80% ticks, checkpoint alpha drift line), pairwise-agreement and rubric-swap tables, and `All / Flips / Stable` interactive swap-pair filter chips.

For notebook or eval-harness pipelines, the Python API exposes every primitive directly:

```python
from judge_drift_check import (
    alpha_bootstrap_ci, canonical_labels, evaluate,
    load_tutor_fixture_parsed, pairwise_agreement,
)

items, judgments = load_tutor_fixture_parsed()
report = evaluate(items, judgments, bootstrap_iterations=200)
labels = canonical_labels(judgments)
ci = alpha_bootstrap_ci(labels, iterations=200, seed=20261223)
print(report.decision, report.score, round(ci.low, 3), round(ci.high, 3))
```

---

## Part 2 — 10–15s SFW H3 Visual-Hook Clip Script ("The Courtroom Scale Swap")

- **Asset Spec:** `12.0s` (`360 frames @ 30 fps`; `288 frames @ 24 fps` fallback), `1280×720` H.264 `yuv420p` `+faststart`, `<= 3.0 MB` social MP4 (`<= 1.2 MB` web preview + `.webp` poster), optional `1080×1920` vertical center-safe crop for Shorts/Reels.
- **Model & Air-Gap Law:** Local ComfyUI MiniMax H3 base + `minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16` (**100% SFW, zero L2/NSFW assets, zero concept LoRAs, zero internal hostnames or credentials**).
- **Hook Timing (`0.0–1.5s`, motion at frame 1):** Two identical clay tablets stamped `A` and `B` are already mid-swap onto a brass courtroom balance scale; the beam tilts immediately toward whichever pan lands first.

### Shot-by-Shot Script & Muted-Feed Caption Timeline

| Shot | Frames (30 fps) | Time | Visual Action & Camera | Burned-In Caption (Muted Feed) |
|---|---:|---|---|---|
| 1 | `0–45` | `0.0–1.5s` | **Hook.** Antique brass balance scale on dark oak bench; identical tablets `A` and `B` already mid-swap at frame 1. Static wide, gentle push-in. | `Same answers. Same judge.` |
| 2 | `46–105` | `1.5–3.5s` | Close on pans: `B` lands in the left pan, `A` in the right. Beam tips hard left toward whoever went first; chalk arrow marks `POSITION`. | `…but the scale tips for whoever went first.` |
| 3 | `106–165` | `3.5–5.5s` | Swap back: `A` returns left, beam tips right. Red wax stamp slams between pans: `FLIP`. Snap zoom + 2-frame hold. | `Swap the order, flip the verdict.` |
| 4 | `166–225` | `5.5–7.5s` | Quick cuts: wooden gavel strikes; bench counter flashes `4 flips / 11 pairs (36.4%)` then `α = 0.421 · unreliable`. | `36.4% order flips. Unreliable alpha.` |
| 5 | `226–285` | `7.5–9.5s` | Overhead 3/4: one tablet unrolls a long parchment scroll; pure length drags the pan down; stamp reads `VERBOSITY 100%`. | `Or it just rewards length.` |
| 6 | `286–330` | `9.5–11.0s` | Pull back to clean flat-lay HTML report: red `BLOCK` banner, SVG bias bars, pairwise kappa & rubric-swap tables, filter chips. | `11 pairs · 4 flips · score 204 · BLOCK` |
| 7 | `331–360` | `11.0–12.0s` | **Payoff.** Static 30-frame hold: `judge-drift-check` + `pip install judge-drift-check` + `jonathonhendersonphd.com`. | `Check your judge before you trust the score.` |

### ComfyUI MiniMax H3 Base Prompt Anchors (SFW, Clean Silhouettes)

- **Style Anchor (shared across shots):** *"Courtroom still life on dark oak bench, antique brass balance scale, warm key light from frame left, shallow depth of field, clean matte silhouettes, muted brass and oxblood palette, no people, no on-screen text, SFW."*
- **Motion Focus:** Single-subject kinetic beam tilt + pan swap (Shots 1–3), parchment scroll unroll weight shift (Shot 5), crisp overhead dissolve to dark-mode report sheet (Shot 6). All text captions composited cleanly in post-production for razor-sharp mobile readability (`375×812`).

---

## Part 3 — Social Launch Thread Drafts (Staged Offline — 0 External Posts)

### A. LinkedIn Post Draft (Attach 12s SFW H3 Clip: "The Courtroom Scale Swap")

> Your LLM-as-a-judge leaderboard says Model B won by +12%.
>
> Did you check what happens when you swap Model A and Model B in the prompt?
>
> In real eval suites, uncalibrated LLM judges quietly flip verdicts under presentation-order swaps, reward longer padded answers, disagree with human raters below chance (`Krippendorff α < 0.667`), or shift reliability completely across prompt checkpoints and tie-handling rubrics.
>
> So I built **`judge-drift-check` (`v0.3.0`)**: a zero-dependency, pure-Python stdlib CLI that audits pairwise judgment logs in milliseconds and blocks untrustworthy eval panels in CI.
>
> Verified output on the bundled 6-item, 3-rater fixture (`rc = 2`):
> `BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214`
>
> What one command checks deterministically:
> - **A/B position-swap flip rate** (`POS-001` / `POS-002`)
> - **Per-rater verbosity bias** (longer-win rate vs `65%`/`80%` bands)
> - **Panel Krippendorff's alpha** + **seeded bootstrap 95% CIs** (`BOOT-001` when CI straddles `0.667`)
> - **Pairwise Cohen's kappa & pairwise alpha** so you see *which* rater broke agreement
> - **Checkpoint calibration drift** (`baseline` vs `run-2` `Δα`)
> - **Rubric-swap sensitivity** (`ab-order`, `ba-order`, `file-order`, `drop-ties`)
> - **ONE zero-CDN offline HTML report** with inline SVG charts + `All / Flips / Stable` filter chips (`63` offline tests in `0.07s`)
>
> Repo, install one-liner, and full tutorial in the first comment.
>
> `#AIEvaluation` `#LLMOps` `#LLMJudge` `#MLOps` `#Python` `#OpenSource`

**First comment (owner-gated once repo is public):**
> Repo & walkthrough: `https://github.com/JhendersonPHD/judge-drift-check`  
> Quickstart: `judge-drift-check --fixture --bootstrap 200 --out report.html`  
> Full tutorial on `jonathonhendersonphd.com`.

---

### B. X / Twitter Thread Draft (6 Posts, Every Post <= 280 Chars)

**Post 1 (Attach 12s SFW H3 Clip: "The Courtroom Scale Swap"):**
> Before trusting an LLM-as-a-judge leaderboard, swap A and B in the prompt.
>
> If the judge flips 36.4% of its verdicts, rewards longer answers, and scores α = 0.421, you're measuring prompt order—not model quality.
>
> I built `judge-drift-check` v0.3.0 (0 deps, stdlib). 🧵

**Post 2:**
> One command on the bundled 3-rater fixture (`--bootstrap 200`, rc=2):
>
> `BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214`

**Post 3:**
> Six deterministic checks, zero external packages:
> • A/B swap flip rate (`POS-001` >25%)
> • Per-rater verbosity longer-win rate (`VERB-001` >=80%)
> • Krippendorff's alpha + seeded bootstrap 95% CI (`REL-001`, `BOOT-001`)
> • Checkpoint calibration drift (`CAL-001`)

**Post 4:**
> v0.3.0 adds two diagnostics teams usually miss:
> • Pairwise Cohen's kappa + pairwise alpha (pinpoints *which* rater drifted—e.g. `human-marco × judge-beta` κ=0.250 vs `× judge-alpha` κ=0.706)
> • Rubric-swap sensitivity across `ab-order`, `ba-order`, `file-order`, `drop-ties`

**Post 5:**
> Why rubric-swap matters: on the same demo panel, switching canonical tie resolution to `drop-ties` swings Krippendorff's alpha by `-0.921` (`0.421` -> `-0.500`), firing `RUB-001`. If policy choices move your band, your eval isn't stable yet.

**Post 6:**
> Emits ONE 14 KB offline HTML report (inline SVG bias/drift charts + filter chips, 0 CDN) + `--json-out` CI twin.
>
> 63 tests in 0.07s · MIT · Python >=3.9 · stdlib only: `[OWNER_REPO_LINK]`

---

### C. Hacker News (`Show HN`) Draft

**Title:**
> Show HN: judge-drift-check – Audit LLM-judge position flips, verbosity bias, and alpha drift

**Maker Comment:**
> Hi HN—I built `judge-drift-check` after repeatedly seeing LLM-as-a-judge eval pipelines report crisp win-rate deltas while hiding massive position-order flips, verbosity bias, and sub-chance inter-rater reliability.
>
> `judge-drift-check` (`v0.3.0`) is a zero-dependency Python stdlib CLI (MIT, Python >= 3.9, 63 deterministic tests) that reads canonical pairwise judgment logs (`judge-drift-check/judgments-1`) and computes six checks in one command:
> 1. **A/B position-swap flips** across `(rater, item)` pairs judged in both orders (`POS-001` block > 25%, `POS-002` warn > 10%).
> 2. **Per-rater verbosity bias** (longer-win rate on non-tie judgments).
> 3. **Nominal Krippendorff's alpha** (with missing-data support) + **seeded percentile bootstrap 95% CIs** (`--bootstrap N --seed S`, flagging `BOOT-001` when the CI straddles the `0.667` tentative band).
> 4. **Pairwise Cohen's kappa and pairwise alpha** per rater pair so you can isolate which judge disagrees with human gold labels.
> 5. **Checkpoint calibration drift** (`baseline` vs subsequent prompt/model checkpoints, `CAL-001`/`CAL-002`).
> 6. **Rubric-swap sensitivity** re-scoring under `ab-order`, `ba-order`, `file-order`, and `drop-ties` (`RUB-001`/`RUB-002`).
>
> On the bundled demo fixture (`judge-drift-check --fixture --bootstrap 200 --out report.html`), it exits `2` (`BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214`) and writes a ~14 KB self-contained offline HTML report with inline SVG charts and interactive swap-pair filters.
>
> Curious how other teams gate judge calibration in CI—especially whether ordinal Krippendorff's alpha for 1–5 Likert rubrics should be the next metric in v0.4.

---

### D. Reddit Launch Draft (`r/LocalLLaMA` / `r/MachineLearning` / `r/MLOps`)

**Title:**
> Built a zero-dependency Python CLI (`judge-drift-check`) to catch LLM-as-a-judge position flips, verbosity bias, checkpoint drift, and rubric sensitivity

**Body:**
> If you use LLM-as-a-judge (local or API models) to rank checkpoints or prompts, a single win-rate percentage hides whether your judge actually agrees with itself.
>
> **`judge-drift-check` (`v0.3.0`)** is a pure-stdlib Python CLI (0 runtime deps, MIT, 63 tests in 0.07s) that takes a canonical pairwise judgments JSON file and checks:
> - A/B presentation-order flip rate
> - Per-rater verbosity (longer-answer) win rate
> - Panel Krippendorff's alpha + seeded bootstrap 95% CI
> - Pairwise Cohen's kappa & pairwise alpha for every rater pair
> - Checkpoint-to-checkpoint calibration drift (`Δα`)
> - Rubric-swap sensitivity (`ab-order`, `ba-order`, `file-order`, `drop-ties`)
>
> Verified run on the bundled demo fixture (`rc = 2`):
>
> ```bash
> judge-drift-check --fixture --bootstrap 200 --out report.html --json-out summary.json
> # -> BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | score 214 | report report.html
> ```
>
> It outputs a single ~14 KB zero-CDN HTML report (inline SVG charts, filterable swap-pair table) plus a diffable JSON summary for PR gates. Happy to hear what input adapters (`inspect_ai`, `promptfoo`, `lm-eval`, JSONL) would make it easiest to drop into your eval workflow.
