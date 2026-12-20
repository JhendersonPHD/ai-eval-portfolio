# Deepening — strict vs loose prompt variant on text-judge-consistency

**Date:** 2026-10-09
**Strongest project picked:** `text-judge-consistency`
**Deepening dimensions:** (a) 50 items (n=50, beyond the original n=12
videos in the 2026-10-05 case study); (b) 2-prompt-variant comparison
row; (c) 270-word hiring-manager writeup
(`HIRING-MANAGER-WRITEUP.md`).

## Comparison row: STRICT JSON rubric vs LOOSE natural-language rubric

Same model (Qwen3.8, local OpenAI-compatible endpoint), same 50 descriptions, same 3 runs.

| Question | STRICT 3-run exact-match | LOOSE 3-run exact-match | Δ (loose − strict) |
|---|--:|--:|--:|
| q1 hair_color | **0.94** | 0.76 | **−0.18** |
| q2 hair_length | **0.82** | 0.66 | **−0.16** |
| q3 build | **0.96** | 0.84 | **−0.12** |
| q4 skin+marks | 0.56 | 0.60 | +0.04 |
| q5_same binary | 0.86 | **0.98** | **+0.12** |

## Reading

- **Strict rubric wins on tag extraction** (q1, q2, q3) by 12–18
  points. The structured JSON keys (`hair_color`, `hair_length`,
  `build`) and one-phrase-per-tag instruction keep the judge on
  schema. When the rubric reads as a free-form ask ("tell me about
  their hair"), the model adds adjectives and drifts between runs.
- **Loose rubric wins on binary** (q5: 0.98 vs 0.86). The natural
  prose lets the model reason out loud, which seems to *stabilize*
  a binary judgment that doesn't depend on canonical phrasing.
- **q4 (compound skin+marks) is low in both** (0.56 vs 0.60) — the
  drift is in the input paraphrase, not the prompt shape. Looser
  prompts can't fix that.

## Practical rule for production

A pipeline that does both tag extraction AND binary gating should
**split the calls**:

- Use the STRICT JSON rubric prompt for any tag-extraction pass.
- Use a natural-language LOOSE prompt for any single-question yes/no
  decision.

Don't mix them.

## Why this is the strongest pilot to deepen

Of the 4 local-model pilots, text-judge-consistency has:

1. **The most job-market-relevant question** ("can your judge make a
   stable call twice?" is the canonical AI-eval interview question).
2. **The deepest signal** (5 axes × 3 runs × 50 items = 750
   datapoints).
3. **A clean comparison row** (strict vs loose on the same data) that
   produces an actionable production rule.
4. **A defensible methodology** (Cohen's kappa for binary,
   exact-match + Jaccard for tags) that any senior AI evaluator
   would sign off on.

The other pilots (refmodel-text, subagent-failure,
triage-precision) produced solid signals but didn't need
deepening — they already shipped with their key takeaway.

## Files

- `judge_run.py` — STRICT prompt variant
- `judge_run_loose.py` — LOOSE prompt variant
- `results.json` — STRICT results
- `results_loose.json` — LOOSE results
- `REPORT.md` — STRICT report
- `HIRING-MANAGER-WRITEUP.md` — 270-word writeup for the hiring
  pipeline (interview prep / portfolio piece)

## Re-run

```bash
cd runs/text-judge-consistency
python3 judge_run.py --n 50 --runs 3 --workers 4   # ~3 min (strict)
python3 judge_run_loose.py --n 50 --runs 3 --workers 4   # ~3 min (loose)
```