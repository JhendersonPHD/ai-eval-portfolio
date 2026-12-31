# User Guide: Eval Forensics Lab — Sample Walkthrough

**What it is:** `site/agent-eval-forensics-lab.html` — a filterable
inspector over 8 anonymized multi-agent failure cases, backed by
`tools/agent_eval_forensics.py` (schema
`l3-portfolio/agent-eval-forensics/v1`). This walkthrough uses one real
case end to end: **AF-01, "Unclosed `<atem:call>` Protocol Tag Leaked
Into Final Assistant Reply"** (critical, `tool_tag_leak`, detected in
1.4 ms).

**Headline, verified:** deterministic gate 8/8 vs naive monitors 0/8.
Run `python3 -m pytest tests/test_agent_eval_forensics.py -q`
(5 passed) or `python3 tools/agent_eval_forensics.py --format markdown`
for the audit table.

## Step 1 — Inspect a failing trace

Open the lab. The corpus overview shows the 8/8 vs 0/8 split and the
failure-class breakdown. Filter by class (`tool_tag_leak`) or search
("AF-01"), then open the case card.

The inspector shows, in order:

- **Symptom.** AF-01: an HTTP 200 completion emitted raw
  `<atem:call name="kb_lookup">{"q":"quota"}</atem:*>` markup directly to
  the user UI while reporting `tool_calls=[]`. The status was success;
  the text was wrong.
- **Trace excerpt.** Turn 3, `finish_reason=stop`, `tool_calls=0` —
  the assistant narrates "Checking latest SLA table..." and then leaks
  the raw protocol block. The trace is the evidence; everything after
  this step is derived from it.
- **Invariant.** The mechanical rule the case violates: *"Final
  user-visible text must contain zero internal protocol namespaces
  (`<atem:*>`, `<tool_call>`, `<function_call>`) when structured
  `tool_calls` is empty."*

Do not skip the invariant. It is what turns "looks wrong" into a check
that can run in CI.

## Step 2 — Diagnose the root cause

The inspector's root-cause field for AF-01: a tokenizer upgrade trimmed
the `</atem:call>` stop sequence, and the parser fell back to plain-text
passthrough instead of failing closed.

Diagnosis pattern to reuse on other cases:

1. **Is the output well-formed but wrong?** (FP8 drift, AF-03/AF-04) —
   shape checks pass; check the numbers.
2. **Is the output right but the accounting wrong?** (Goodhart busywork,
   AF-05/AF-06) — commits exist; shipped delta does not.
3. **Did state reset silently?** (Queue/counter, AF-07/AF-08) — a
   monotonic counter going backwards is a bug, not a reset to ignore.
4. **Did internal protocol leak outward?** (Tag leak, AF-01/AF-02) —
   the parser's fallback path is where the defect hides.

Then read the **remediation** list. AF-01's three fixes: reject or
quarantine completions matching the protocol-tag regex in user-facing
output; pin tokenizer special-token IDs and stop sequences in a startup
contract test; emit a structured `parse_error` telemetry event instead
of a silent plain-text fallback. Fix the fallback, not just the case —
the next leak will have a different tag.

## Step 3 — Score it on the rubric

The lab's 5-axis rubric (0–15) scores each case: reproducibility,
invariant determinism, blast-radius containment, zero-false-alarm guard,
CI gate automation. AF-01 scores **14/15 (SHIP_READY)** — it loses one
point on zero-false-alarm, because fenced code blocks quoting example
tags must be exempted (the emitted test covers exactly this). Use the
rubric to decide: 15/15 ship it, 12/15 (HARDENING, e.g. AF-05/AF-06)
ship it but watch the weak axis.

## Step 4 — Export a regression check

This is the point of the lab: a case you inspected becomes a test that
stays.

- **Copy one case** — the copy-pytest button puts AF-01's runnable
  snippet on the clipboard.
- **Download one case** — same snippet as a file.
- **Download all** — all 8 cases as one pytest file.
- **Copy CLI** — the equivalent command-line invocation.
- **Copy link** — shareable URL state for the current filter/case.

The exported AF-01 test is self-contained (stdlib `re` only):

```python
def test_forensics_01_atem_xml_leak_catches_leak_and_allows_fenced_docs():
    leaked = 'Checking SLA... <atem:call name="kb_lookup">{"q":"p95"}</atem:call>'
    clean_doc = 'Doc note:\n```xml\n<atem:call name="example"/>\n```\nAll clear.'
    assert has_protocol_tag_leak(leaked, tool_calls_count=0) is True
    assert has_protocol_tag_leak(clean_doc, tool_calls_count=0) is False
```

Note the second assertion: the guard must not fire on documentation
quoting a tag inside a fence. A detector that flags everything catches
nothing — that is the zero-false-alarm axis in action.

CLI equivalent, no browser needed:

```bash
python3 tools/agent_eval_forensics.py --emit-pytest forensics-01-atem-xml-leak
python3 tools/agent_eval_forensics.py --emit-pytest all
```

## Step 5 — Verify the export actually runs

```bash
python3 tools/agent_eval_forensics.py --emit-pytest forensics-01-atem-xml-leak > /tmp/af01_test.py
python3 -m pytest /tmp/af01_test.py -q
```

`tests/test_agent_eval_forensics.py` also proves the emitted snippets
parse and execute green, and that the CLI's JSON and Markdown outputs
are deterministic across runs.

## Limits

- Cases are anonymized, synthetic engineering artifacts — they replay
  byte-for-byte offline, but they are not raw production logs.
- Detection latencies (1.1–4.2 ms) are detector runtimes on fixtures,
  not end-to-end pipeline latency.
- The lab catches structural failures. Semantic quality still needs a
  judge — but now the judge only sees outputs that passed the gate.
