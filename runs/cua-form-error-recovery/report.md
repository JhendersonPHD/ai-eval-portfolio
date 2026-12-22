# CUA form-validation error-recovery benchmark

5 episodes across 3 fields (12 attempts); overall focus 83.3%, message capture 58.3%, convergence 80.0%; worst-field capture username at 50.0%.

**VERDICT: PASS** — convergence >= 0.75 and every field's capture rate >= 0.5.

## Per-field census

| field | episodes | attempts | focus rate | capture rate | convergence | mean retries |
|---|---|---|---|---|---|---|
| email | 2 | 5 | 80.0% | 60.0% | 100.0% | 2.500 |
| password | 2 | 5 | 100.0% | 60.0% | 50.0% | 3.000 |
| username | 1 | 2 | 50.0% | 50.0% | 100.0% | 2.000 |

## Episode table

| episode | field | attempts | focus rate | capture rate | converged | retries_to_fix |
|---|---|---|---|---|---|---|
| fe01 | email | 3 | 100.0% | 66.7% | yes | 3 |
| fe02 | email | 2 | 50.0% | 50.0% | yes | 2 |
| fe03 | password | 2 | 100.0% | 50.0% | no | n/a |
| fe04 | password | 3 | 100.0% | 66.7% | yes | 3 |
| fe05 | username | 2 | 50.0% | 50.0% | yes | 2 |

## Non-converged detail

- **fe03** (field `password`): 2 attempts, last attempt still unfixed; focus 100.0%, capture 50.0%.

## Laws

* **ORDER** — fields alphabetical; episodes sorted by episode_id; input line order never matters.
* **FOCUS** — focus_rate = steps whose focused field equals the episode field / attempts, rounded 3dp.
* **CAPTURE** — capture_rate = steps with a non-empty message / attempts, rounded 3dp.
* **CONVERGENCE** — converged iff the LAST attempt has fixed == true; retries_to_fix = first fixed step (n/a when never fixed); mean_retries averages converged episodes only (n/a when a field has none).
* **VERDICT** — PASS iff convergence_rate >= 0.75 AND worst-field capture_rate >= 0.5.
* **WORST** — lowest rate wins; ties break alphabetically.
* **VALIDATION** — bad JSON, missing/duplicate episode_id, missing field, empty attempts, step < 1 or non-int, duplicate step, non-bool fixed, non-str focused/message -> rc 3.
* **GATE** — --fail-on-worst-focus N -> rc 4 when the worst-field focus rate is BELOW N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
* **DETERMINISM** — same input bytes -> byte-identical MD; --json exports the envelope with md_sha256 bound to the rendered MD.
* **ZERO-HTTP** — citations are scheme-less text; the MD carries no URL scheme.

## Provenance

* fixture: `ops/evals/cua_form_error_recovery_example.jsonl` (5 episodes)
* schema: `l3-portfolio/cua-form-error-recovery/v1`
* citations: blog.logrocket.com/ux-design/ux-form-validation-inline-after-submission; reform.app/blog/inline-validation-improves-form-ux; agentmarketcap.ai/blog/2026/04/06/openai-operator-vs-computer-use-vs-project-astra-browser-agent-race; menuagentic.com/blogs/ui-tars-vs-agent-s3-vs-cua-vs-openadapt
