# Quickstart Verification — 3 Steps, Offline

For hiring teams: prove the two flagship labs work in under a minute,
with no network, no API keys, no installs beyond Python 3.12 + pytest
(verified on Python 3.12.3, pytest 8.3.3).

Run everything from the repo root:

```bash
cd l3-portfolio/ai-eval-portfolio
```

## Step 1 — Run the flagship test suites

```bash
python3 -m pytest tests/test_agent_eval_forensics.py tests/test_llm_serving_roofline.py -q
```

Expected: **11 passed** (forensics 5, roofline 6), ~6 s. These cover
the two flagship labs: multi-agent failure forensics (8/8 cases caught
in 1.1–4.2 ms) and the LLM serving roofline simulator (4 hardware
presets, ridge-point regimes).

If anything fails, stop here — the rest of the guide assumes a green
baseline.

## Step 2 — Run one gate by hand

```bash
python3 site/oss-tools/wilson_ci_gate.py --demo
```

Expected output:

```
Wilson CI [0.7149, 0.9166] p=0.84 (42/50) min_lower=0.7
PASS
```

This is one of 18 stdlib-only statistical gate CLIs
(`site/oss-tools/*_gate.py`). Exit codes are `0` pass / `1` fail /
`2` input problem, so any gate drops straight into CI.

## Step 3 — Open the labs

Serve the site locally and open the two flagship labs:

```bash
python3 -m http.server 8000 --directory site
# then open http://localhost:8000/agent-eval-forensics-lab.html
# and http://localhost:8000/llm-serving-roofline-lab.html
```

Both labs are static HTML/CSS/JS — no build step, no CDN. In the
forensics lab, open case AF-01 and export its pytest regression check
(see `docs/forensics-lab-guide.md`). In the roofline lab, switch
presets and watch the regime label flip from `MEMORY_BOUND` to
`COMPUTE_BOUND` as concurrency rises (see
`docs/roofline-lab-guide.md`).

## Known state, stated plainly

- `tests/test_benchmark_card_lab.py`: **8 passed, 2 failed** on
  2026-12-31. The failures are a real drift, not a flake: the
  uncommitted `site/recruiter-benchmark-card.json` says 7,341 total /
  7,336 tests, while `benchmark-card-lab.js` still says 7,105 / 7,100.
  Fix = re-sync one of the two; the test exists to catch exactly this.
- All other checks in this guide were run live on 2026-12-31 and
  produced the outputs quoted above.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `pytest: command not found` | `python3 -m pip install pytest` (once) |
| Import errors in roofline/forensics | You are not in the repo root — `cd` there first |
| Port 8000 taken | `python3 -m http.server 8001 --directory site` |
| Tests pass but a lab page is blank | Hard-refresh; labs load local JS only, no network needed |
