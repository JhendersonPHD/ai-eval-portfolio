# Demo Walkthrough Transcript — 2 Minutes

**Purpose:** Technical narration for a two-minute screen demo covering the
LLM Serving Roofline Lab and the Eval Forensics Lab. No consulting pitch,
no client names, no L2 material. Every number below was verified live on
2026-12-31 against the tools cited; re-run the commands before recording.

**Runtime budget:** ~300 spoken words at ~150 words/minute. Bracketed
cues are screen actions, not narration. Do not read the grounding
tables aloud.

## Narration (read aloud)

> [0:00–0:10 — Title screen: portfolio index, both lab cards visible.]
> "This is an evaluation portfolio built to be run, not just read.
> Two labs, two questions. First: is my serving workload limited by
> compute or by memory? Second: why did this agent trace fail, and
> what test proves it stays fixed?"
>
> [0:10–0:45 — Open `site/llm-serving-roofline-lab.html`, preset
> `r9700_dflash2`, default workload: 32,768-token context,
> concurrency 4, 85% prefix-cache hit rate.]
> "The Roofline Lab is an analytical model — stated hardware ceilings,
> not live measurements. Decode reads weights to produce one token at
> a time, so its arithmetic intensity is low. On this workstation
> preset, intensity is 8.87 FLOPs per byte against a ridge point of
> 300. That is memory-bound by a factor of thirty. The model reports
> 198.4 aggregate tokens per second and 939 milliseconds to first
> token. The useful output is not the point estimate — it is the knee:
> raise concurrency and watch aggregate throughput peak near four
> streams, then fall, while headroom goes negative at 32 streams.
> That crossing tells you when more streams stop buying throughput
> and start buying queueing."
>
> [0:45–1:05 — Switch preset to `dgx_b200_nvfp4`; same workload.]
> "Same workload, server preset: 1,031 tokens per second, 128
> milliseconds to first token. The ridge moves with hardware, not
> with the model — 560 FLOPs per byte on the B200, 1,831 on the
> DGX Spark's unified memory. So the lab's job is envelope comparison
> before you buy or tune hardware, then you confirm with a real
> benchmark."
>
> [1:05–1:45 — Open `site/agent-eval-forensics-lab.html`, filter
> `tool_tag_leak`, open case AF-01.]
> "The Forensics Lab starts from a trace that looks like success:
> HTTP 200, `finish_reason=stop`, zero tool calls — and raw protocol
> markup leaked into the user reply. A naive monitor catches zero of
> eight cases in this corpus. A deterministic gate — one mechanical
> invariant, zero protocol namespaces in user-visible text — catches
> eight of eight, in 1.4 milliseconds for AF-01. The case scores
> 14 of 15 on a five-axis rubric, losing one point because fenced
> code blocks quoting example tags must be exempted. The fix is not
> the case: pin the tokenizer stop sequence, fail closed on parse
> errors, and export the case as a pytest regression check. The
> detector is stdlib-only and runs in CI."
>
> [1:45–2:00 — Show exported AF-01 test running green; return to index.]
> "Both labs export what they find: a roofline sweep you can re-run
> from the CLI, and a test that stays after the demo ends. Everything
> here replays offline and deterministically. That is the whole
> claim — measure the knee, gate the invariant, keep the test."

## Grounding — Roofline Lab

- Source: `tools/llm_serving_roofline.py`, schema
  `l3-portfolio/llm-serving-roofline/v1` (`ANALYTICAL_MODEL`).
  Guide: `docs/roofline-lab-guide.md`.
- Default point (verified 2026-12-31): context 32,768 tok,
  concurrency 4, prefix-cache hit 85.0%, output 512 tok,
  decode share 0.70. Preset `r9700_dflash2`: `MEMORY_BOUND`,
  AI 8.87 vs knee 300.0 FLOP/B, steady 198.4 tok/s, TTFT 938.9 ms,
  KV cache 3.78 GiB, headroom +9.52 GiB (HEALTHY).
- Same workload, `dgx_b200_nvfp4`: 1,031.3 tok/s, TTFT 128.4 ms,
  knee 560.0 FLOP/B, headroom +113.95 GiB. `dgx_spark_nvfp4`:
  39.5 tok/s, knee 1,831.5 FLOP/B. `nvfp4_workstation`: 430.7 tok/s,
  knee 467.6 FLOP/B.
- Concurrency sweep on `r9700_dflash2` (verified): 1 stream
  169.3 agg tok/s; 4 streams 198.4; 32 streams 126.4 agg tok/s,
  per-stream 4.0 tok/s, TTFT 3,457.5 ms, headroom −2.08 GiB.
- Tests: `python3 -m pytest tests/test_llm_serving_roofline.py -q`
  — 6 passed (2026-12-31, run with the Forensics suite below).
- Honesty limit: ceilings are nominal peak TFLOPS / headline
  bandwidth; efficiency factors are per-preset assumptions, not
  measurements. No thermal, power, or interconnect modelling.

## Grounding — Forensics Lab

- Source: `tools/agent_eval_forensics.py`, schema
  `l3-portfolio/agent-eval-forensics/v1`
  (`ANONYMIZED_FORENSICS_CORPUS`). Guide:
  `docs/forensics-lab-guide.md`.
- Headline (verified 2026-12-31): deterministic gate 8/8 (100.0%)
  vs naive monitor 0/8, over 8 anonymized cases (AF-01–AF-08).
- AF-01: `tool_tag_leak`, critical, detected in 1.4 ms, rubric
  14/15 (`SHIP_READY`). AF-07 and AF-08 score 15/15; AF-05 and
  AF-06 score 12/15 (`HARDENING`).
- Export: `python3 tools/agent_eval_forensics.py --emit-pytest
  forensics-01-atem-xml-leak` (stdlib `re` only); `--emit-pytest
  all` emits all 8 cases.
- Tests: `python3 -m pytest tests/test_agent_eval_forensics.py -q`
  — 5 passed (2026-12-31). Combined run with Roofline: 11 passed.
- Honesty limit: cases are synthetic, anonymized engineering
  artifacts replaying byte-for-byte offline; detection latencies
  (1.1–4.2 ms) are detector runtimes on fixtures, not end-to-end
  pipeline latency.

## Recording checklist

- [ ] Re-run both pytest commands and the two CLI commands above;
      update any changed number before recording.
- [ ] Confirm no L2 names, LAN IPs, or secrets appear on screen
      (air-gap: L3 only).
- [ ] Keep the narration to the scripted ~300 words; grounding
      tables stay in this file, not on screen.
- [ ] No push, no external sends — local recording only.
