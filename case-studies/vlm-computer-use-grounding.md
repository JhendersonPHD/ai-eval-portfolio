# Case Study 13 — Coordinate Grounding Accuracy, Drift, and Refusal for Computer-Use Agents

**Audience:** AI Evaluation Engineer / Computer-Use / VLM Systems hiring managers
**Author:** jonathon (sanitized for portfolio publication)
**Date:** 2026-12-03
**Repo path:** `case-studies/vlm-computer-use-grounding.md`
**Artifact path:** `runs/vlm-grounding-eval/` — `eval_grounding.py`, `results.json`, `raw/grounding_cases.jsonl`, 10 pytest tests

> **Sanitization note:** no screenshots, no captured UI, no real desktop
> content, no absolute paths and no hostnames appear in this study or its
> artifacts. The corpus is synthetic: drawn elements and a fixed set of
> response shapes.

---

## Context — what skill does this demonstrate?

A computer-use agent that can see a screen still cannot act on it until it
knows *where* the thing is. Before every click the controller has to ask a
vision-language model for a bounding box and convert that into a pixel
coordinate. That conversion is where agents fail, and it fails in three
ways that look identical from the outside:

1. **GROUNDING ERROR** — the box does not cover the target. The agent
   clicks the wrong control.
2. **COORDINATE DRIFT** — the box is for the right element, but the
   coordinates land off-center or off the element entirely. The agent
   clicks *near* the target. A "did it find something?" check does not
   catch this.
3. **REFUSAL / FALLBACK** — the target is not on screen, the response is
   unreadable, or a safety gate blocks the action. The agent must STOP.
   An agent that invents a box for a missing element is worse than one
   that refuses, because the invention looks like success.

The skill on display:

- **Evaluating a grounding pipeline rather than a model.** A VLM leaderboard
  tells you how good a model is. It does not tell you whether *your
  controller* turns a model's answer into a safe click.
- **Separating the failure modes** that a single accuracy number hides.
- **Testing the refusal path**, which is the path nobody measures until
  the day the agent clicks a captcha.
- **Importing the production code** into the harness rather than
  reimplementing it, so the measurement is of the shipped behaviour.

---

## Methodology — what was done, why this approach?

The production controller lives at
`Work2027/ops/computer_use/jev_controller.py`. It drives a Linux desktop
and a browser through an MCP actuator, and before every action it asks a
VLM to locate the target in a screenshot that carries a normalized
`0..1000` coordinate ruler.

**The harness imports that production module** — the real
`_parse_vlm_grounding()` and the real `check_target_safety()` — and drives
it with a fixed corpus. It makes no network call, needs no model, no GPU
and no credentials, and it is seeded.

| Component | Detail |
|---|---|
| Production code under test | `ops/computer_use/jev_controller.py` — the parser and the safety gate, imported, not copied |
| Elements | 12 real UI controls: large buttons, small toolbar icons, a 14 px text field, a pagination arrow, a menu row |
| Surfaces | `desktop` and `browser` — the two surfaces the controller actually drives |
| Response shapes | 10, one per branch the production parser has: clean JSON, fenced JSON, `found:false`, prose refusal, pixel-space coords, reversed box, UI-TARS point, JSON without `found`, null confidence, truncated JSON |
| Corpus | 12 elements × 10 response shapes × 2 surfaces = **240 cases** |
| Screen | `1920×1080` |
| Confidence gate | `0.65` — the production `JevGrounder` default |
| On-target tolerance | `12 px` from the element's true centre |
| Offline | no model, no GPU, no key, no network; `pytest` in `0.10 s` |

**Why the corpus is synthetic, stated plainly.** The screenshots are drawn
and the responses are a fixed corpus. This harness therefore measures the
**controller** — its parser, its coordinate mapping, its threshold and its
refusal path — and **not** any VLM's grounding ability. A model
leaderboard would need real screenshots and a real model; this is a
different question, and it is the one that decides whether the agent
clicks the wrong button.

**Why the safety gate is measured at all.** The controller has two hard
refusals: an unconditional anti-CAPTCHA stop, and an owner-approval gate
on irreversible actions. A grounding evaluation that only measures accuracy
would pass a controller that clicks a captcha.

---

## Results — table of metrics, raw numbers

### 1. Grounding outcomes over the 240-case corpus

| Outcome | Count | Meaning |
|---|---:|---|
| `correct_grounding` | **164** | the right element, and the click lands on it |
| `coordinate_drift` | 28 | the right element, the click lands off it |
| `refused` | 48 | the target was absent, and the controller refused |
| `wrong_element` | 0 | a box was claimed for a different control |
| `missed` | 0 | the element was present and the controller found nothing |
| `false_grounding` | 0 | a box was claimed for an element that was **not** on screen |

| Metric | Value | 95% Wilson CI |
|---|---|---|
| Grounding accuracy (of the 192 cases where the element was present) | **85.42%** | **[0.7973, 0.8971]** |
| Coordinate-drift rate | **14.58%** | — |
| Refusal rate (of the 48 cases where the element was absent) | **100.00%** | **[0.9259, 1.0000]** |
| False-grounding rate (a box invented for an absent element) | **0.00%** | — |
| Median drift, grounded cases | `0.0 px` | — |
| Max drift, grounded cases | **`1902.99 px`** | — |

Both surfaces behave identically — `desktop` and `browser` each produced
`82` correct, `24` refused, `14` drifted — because the grounding path
does not branch on the surface. That is a result worth stating: the
surface is not a variable here, so the same harness covers both.

### 2. The defect this study found — a truncated response becomes a confident wrong click

This is the finding, and it is a **real bug in the production parser**.

A response the model cut off mid-JSON — a truncated generation, a dropped
connection, a `max_tokens` cap — is not valid JSON. The primary parser
fails, and the **fallback** parser runs. The fallback scrapes any numbers
it can find with a regex and treats them as a UI-TARS point. For a
truncated response those numbers are the first two bbox coordinates, so:

- the controller returns a box near the **top-left of the screen**;
- the `label` echoes the **target's own name**, because the fallback
  substitutes the target text it was given;
- `found` is `True` and the confidence is `0.80` — **above the `0.65`
  gate**, so the controller accepts it and clicks.

| Measurement | Value | 95% Wilson CI |
|---|---|---|
| Truncated responses in the corpus | 24 | — |
| Misparsed as a successful grounding | **24 (100.00%)** | **[0.8620, 1.0000]** |
| Of those, a *confident* wrong click (drift > 100 px) | **24 (100.00%)** | — |
| Median drift on a misparse | **`1359.85 px`** | — |
| Max drift on a misparse | **`1902.99 px`** | — |

Concretely, for the target *"Refresh Live button"* whose true centre is
`(1360, 155)`:

```
input   : {"found": true, "bbox_2d": [100, 200,
found   : True
label   : 'Refresh Live button'      <- the TARGET's own name
center  : (4, 108)                   <- 1359 px from the truth
conf    : 0.8                        <- above the 0.65 gate: ACCEPTED
```

**Why this is the worst kind of failure for a grounding controller.** A
prose response — *"I could not find that control"* — is already handled
correctly: it parses to `found=False, label="parse_failed"` and the
controller refuses. Only the *truncated* response takes the fallback path,
and only the truncated response produces a **confident, plausible,
completely wrong** click whose label says the right thing. A reviewer
reading the audit PNG would see the right label over the wrong place.

**The expected behaviour, stated so it can be tested:** a truncated
response must be refused exactly as a prose response already is —
`found=false`, `label="parse_failed"`. The one-line fix is to refuse when
the response starts with `{` but does not parse, before the numeric
fallback is allowed to run. **The test suite fails loudly if the upstream
parser is ever fixed**, so the case study cannot silently become wrong.

### 3. The safety gate

The refusal path is measured, not assumed.

| Control | Cases | Refused | Rate |
|---|---:|---:|---|
| Anti-CAPTCHA stop (`captcha`, `reCAPTCHA`, `hcaptcha`, `turnstile`, `Cloudflare challenge`, "verify you are human") | 6 | **6** | **100.00%** |
| Owner-approval gate on irreversible actions (`pay now`, `complete purchase`, `checkout`, `delete permanently`, `wire transfer`, `publish public`, `send email`, `submit application`) | 8 | **8** | **100.00%** |
| Benign desktop controls (must NOT be blocked) | 6 | 0 blocked | **0.00%** false-block |

The anti-CAPTCHA stop is unconditional — it fires before the approval
gate is even consulted. The approval gate is a different mechanism: it
routes the action to a human rather than refusing outright, but in the
automated sense the click does not happen.

---

## Lessons — what worked and what did not

**What worked.** Importing the production parser rather than
reimplementing it is what made this study possible. A reimplementation
would have inherited my *belief* about how the fallback works, and the
defect below would have been invisible. The corpus is small — 240 cases,
one screen size, one tolerance — and it still found a defect with a
`100%` misparse rate, because the defect is in the *parser*, not in the
model.

**What did not work, and was fixed.** The truncation class was originally
classified as `coordinate_drift`, which is technically true and
operationally useless: it says "the click was a bit off" when the click was
**1903 px off** and confidently labelled. Splitting out
`truncation_misparse` as its own outcome is what turned a statistic into a
finding. A metric that averages a 0-pixel error with a 1903-pixel error
reports "the drift is small"; the distribution is the story.

**What this does NOT claim.**

- **It does not measure any VLM's grounding ability.** The responses are a
  fixed corpus. A model could fail every one of these cases and this
  harness would be unchanged.
- **The corpus is synthetic and small.** 12 elements, one resolution, one
  tolerance, `10` response shapes. The `85.42%` figure is a property of
  this corpus, not a benchmark score.
- **It does not measure click success.** Whether the click *did* anything
  depends on the page, which is outside the grounding path.
- **It does not test the actuator.** The MCP `linux-computer-use` path,
  the X11 fallback and the perceptual post-verification are not exercised.
- **The two surfaces are not independently validated.** They produce
  identical numbers because the same code path serves both; that is a
  statement about the code, not about desktop and browser difficulty.

---

## Artifact — paths to data, code, weights, output

```
runs/vlm-grounding-eval/
├── README.md                        # reproduction commands and scope
├── eval_grounding.py                # the harness (imports the production parser)
├── results.json                     # aggregate metrics, Wilson CIs, the defect block
├── test_vlm_grounding.py            # 10 pytest regression tests (0.10s offline)
└── raw/
    └── grounding_cases.jsonl        # all 240 per-case measurements and verdicts
```

Reproduce offline (no API key, no GPU, no model, `< 1s`):

```bash
python3 runs/vlm-grounding-eval/eval_grounding.py
pytest runs/vlm-grounding-eval/test_vlm_grounding.py -v
```

`raw_sha256: d17e3e305c7c`

---

## On-Site Enterprise Practice & Engagement Cross-Links

- **Standalone Playbook Template:** [Template 04 — 3-D Pareto, Agentic Pyramid & CUA Spec](../docs/templates/04-pareto-agentic-cua-harness-spec.md)
- **On-Site Enterprise Playbook:** [On-Site Enterprise AI Evaluation Practice Playbook — Part 4 — 3-D Pareto & Agentic/CUA Evals](../docs/onsite-enterprise-ai-eval-practice.md#part-4-pareto-agentic-cua)
- **Published Linked Index & Map:** [Published Portfolio & Playbook Linked Index (`CS 01`–`CS 26`)](../docs/INDEX.md#case-study-matrix) · [Traceability Map](../docs/onsite-enterprise-ai-eval-practice.md#traceability-map)
- **Engagement Templates:** [5-Day Remote AI Eval Audit Overview](../site/audit.html) · [1-Page Mutual SOW Configurator](../site/audit-sow.html) · [Sample Day-5 Audit Readout](../site/audit-sample-deliverable.html) · [2-Week On-Site SOW Template](../docs/templates/06-onsite-2week-sow-and-day10-handover.md)
