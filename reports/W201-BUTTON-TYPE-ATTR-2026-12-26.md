# W201 — explicit button `type` audit

Schema `l3-portfolio/button-type/v1` · root `/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio/site` · rc **1**

**140** HTML files · **2623** `<button>` · **2623** judged (0 template/noscript exempt) · **2** inside a form · **0** nested forms ignored · **126** pages with buttons · **0** SFW-refused pages

## Laws

|law|class|meaning|count|
|---|---|---|---|
|B1|error|missing/empty type -> spec default SUBMIT|38|
|B2|error|invalid type token -> fallback SUBMIT|0|
|A1|advisory|computed submit with no form owner (dead semantics / scripted button)|38|
|A2|advisory|form= reference cannot resolve|0|
|A3|advisory|duplicate type attributes on one button|0|

## Top 15 pages by findings

|page|B1|B2|A1|A2|A3|buttons|in-form|
|---|---|---|---|---|---|---|---|
|phd-grant-eval-crosswalk.html|6|0|6|0|0|6|0|
|jepa-vs-llm-eval-translation-matrix.html|5|0|5|0|0|17|0|
|agent-index.html|1|0|1|0|0|1|0|
|architecture.html|1|0|1|0|0|25|0|
|audit.html|1|0|1|0|0|7|0|
|coordinate-ruler-perceptual-gate.html|1|0|1|0|0|2|0|
|decoy-roster-identity-gate.html|1|0|1|0|0|2|0|
|eval-benchmark-reproducibility.html|1|0|1|0|0|2|0|
|eval-pipeline-production.html|1|0|1|0|0|2|0|
|eval-reproduction-guide.html|1|0|1|0|0|2|0|
|golden-set-construction.html|1|0|1|0|0|2|0|
|interview-mode.html|1|0|1|0|0|28|0|
|judge-inter-run-consistency.html|1|0|1|0|0|2|0|
|judge-prompt-variant-comparison.html|1|0|1|0|0|2|0|
|judge-prompt-variant-matrix.html|1|0|1|0|0|2|0|

## Findings

|law|page|line|detail|
|---|---|---|---|
|B1|agent-index.html|259|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|architecture.html|7|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|audit.html|216|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|coordinate-ruler-perceptual-gate.html|76|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|decoy-roster-identity-gate.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|eval-benchmark-reproducibility.html|63|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|eval-pipeline-production.html|63|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|eval-reproduction-guide.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|golden-set-construction.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|interview-mode.html|7|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|jepa-vs-llm-eval-translation-matrix.html|859|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|jepa-vs-llm-eval-translation-matrix.html|864|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|jepa-vs-llm-eval-translation-matrix.html|869|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|jepa-vs-llm-eval-translation-matrix.html|874|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|jepa-vs-llm-eval-translation-matrix.html|879|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|judge-inter-run-consistency.html|59|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|judge-prompt-variant-comparison.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|judge-prompt-variant-matrix.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|lora-eval-on-domain-corpus.html|63|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|memory-split-brain-and-fact-drift-gate.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|meta-mcp-tool-discovery-firewall.html|65|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|multi-agent-falsification-gates.html|64|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|multi-provider-quota-routing.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|multimodal-judge-comparison.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|multimodal-reference-purity-and-node-parity-gate.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|multimodal-temporal-qa-calibration.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|phd-grant-eval-crosswalk.html|188|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|phd-grant-eval-crosswalk.html|189|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|phd-grant-eval-crosswalk.html|190|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|phd-grant-eval-crosswalk.html|191|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|phd-grant-eval-crosswalk.html|192|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|phd-grant-eval-crosswalk.html|193|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|playground.html|8|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|proof-matrix.html|12|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|safety-eval-pipeline.html|63|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|silent-gateway-quota-rot-and-canary-failover.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|test-suite-production-ledger-pollution-gate.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|
|B1|vlm-computer-use-grounding.html|58|implicit submit (no type attribute) outside any form: spec default is submit: silently arms if this markup moves into a form; declare type="button" unless it submits|

Sources: MDN Web/HTML/Reference/Elements/button (type: submit is default when missing/empty/invalid; 'be sure to set type to button'); reactstrap #382 + ClickHouse click-ui #1092 (accidental-submit incidents); splitforms.com Enter-key implicit submission; client-side-form.com implicit submission and the Enter key (all live-checked 2026-12-26).
