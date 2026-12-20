# vlm-grounding-eval — CS 13

Offline evaluation of the **production** computer-use grounding pipeline in
`Work2027/ops/computer_use/jev_controller.py`.

## What this measures

The shipped parser, coordinate mapping, confidence threshold and refusal
path — driven with a fixed corpus of 240 cases (12 UI elements x 10
response shapes x 2 surfaces).

It does **not** measure a VLM's grounding ability. The screenshots are
synthetic and the responses are a fixed corpus. That distinction is the
point: this is a controller evaluation, not a model leaderboard.

## Reproduce

```bash
python3 eval_grounding.py                       # writes results.json + raw/
pytest test_vlm_grounding.py -v                 # 10 tests, offline
```

No API key, no GPU, no model, no network. Runs in under a second.

## The defect it found

A response truncated mid-JSON is misparsed by the production fallback
parser into a **confident, wrong click** (up to 1903 px from the truth)
with the target's own name echoed back as the label. A prose response is
already refused correctly; only the truncated one takes the numeric
fallback path.

`test_the_truncation_defect_is_still_measured` FAILS LOUDLY if the
upstream parser is fixed, so the case study cannot silently become wrong.

## Files

| File | What |
|---|---|
| `eval_grounding.py` | the harness — imports the production parser and safety gate |
| `results.json` | aggregate metrics, Wilson CIs, the defect block, the safety-gate matrix |
| `raw/grounding_cases.jsonl` | all 240 per-case measurements and verdicts |
| `test_vlm_grounding.py` | 10 regression tests |

`raw_sha256: d17e3e305c7c`
