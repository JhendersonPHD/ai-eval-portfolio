# CSP directive conflict audit

**Schema** — `l3-portfolio/csp-directive-lint/v1`

|metric|value|
|---|---|
|exit code|2|
|lines seen|31|
|policies parsed|7|
|unreadable lines|1|
|findings|14|
|advisories|7|

## Findings

|line|route|law|kind|detail|
|---|---|---|---|---|
|9|/case-studies/rag-eval.html|P1|missing_default_src|no default-src directive, so the absent fetch directives fall through to allow-anything; unguarded: child-src, connect-src, font-src, frame-src, img-src, manifest-src, media-src, object-src, prefetch-src, script-src-attr, script-src-elem, style-src-attr, style-src-elem, worker-src|
|9|/case-studies/rag-eval.html|P4|script_src_unsafe_eval|script-src allows 'unsafe-eval'; no nonce or hash neutralises it|
|9|/case-studies/rag-eval.html|P5|script_src_unsafe_inline|script-src allows 'unsafe-inline' with no nonce and no hash, so any injected inline script executes|
|9|/case-studies/rag-eval.html|P9|frame_ancestors_missing|no frame-ancestors, so the page can be framed; frame-ancestors is a non-fetch directive and default-src does not cover it|
|9|/case-studies/rag-eval.html|P10|base_uri_missing|no base-uri, so an injected <base> retargets every relative URL; base-uri is a non-fetch directive and default-src does not cover it|
|14|/case-studies/agent-redteam.html|P6|duplicate_directive|script-src appears 2 times; W3C CSP3 keeps the FIRST (index 1) and ignores the rest (index 2), so the later text is dead policy|
|17|/case-studies/llm-judge.html|P2|default_src_universal|default-src contains universal source(s) * — the fallback chain bottoms out on no guard at all|
|17|/case-studies/llm-judge.html|P3|script_src_universal|script-src contains universal source(s) *|
|17|/case-studies/llm-judge.html|P8|object_src_universal|object-src contains universal source(s) *|
|20|/case-studies/prompt-injection.html|P7|script_src_data_or_blob|script-src allows data:, blob:, a same-policy bypass for attacker-authored script|
|20|/case-studies/prompt-injection.html|P11|strict_dynamic_inert|script-src carries 'strict-dynamic' with no nonce and no hash, so it is inert — and it makes the browser ignore the host allowlist beside it|
|24|/about.html|P9|frame_ancestors_missing|no frame-ancestors, so the page can be framed; frame-ancestors is a non-fetch directive and default-src does not cover it|
|24|/about.html|P10|base_uri_missing|no base-uri, so an injected <base> retargets every relative URL; base-uri is a non-fetch directive and default-src does not cover it|
|31|(unreadable)|E0|entry_incomplete|no known CSP directive name in the policy|

## Advisories (rc-neutral)

|line|route|id|kind|detail|
|---|---|---|---|---|
|14|/case-studies/agent-redteam.html|A4|mixed_case_directive_name|directive name 'Script-Src' is not lower-case; names are case-insensitive, so this is legal and is the classic way a duplicate slips past a reader|
|24|/about.html|A5|report_only_policy|the header is Content-Security-Policy-Report-Only, so nothing is enforced; every law above still fires but the browser only reports|
|28|/contact.html|A1|unsafe_inline_ignored_by_nonce|script-src carries 'unsafe-inline' next to a nonce or hash, so the browser ignores it — delete it so a dropped nonce cannot silently re-open the page|
|28|/contact.html|A2|host_wildcard_source|script-src carries scoped wildcard(s) *.cdn.example.com — broad but not universal|
|28|/contact.html|A3|http_scheme_source|img-src carries http source(s) http://cdn.example.com — CSP3 also matches their secure variants, so the intent is ambiguous|
|28|/contact.html|A6|empty_source_list|font-src has an empty source list, which means 'none' — not 'unrestricted'|
|28|/contact.html|A7|unknown_directive|'upgrade-insecure-request' is not a known CSP3 directive; a typo is dropped by the browser with no error|

## Parsed directives

|line|route|report-only|index|name|sources|
|---|---|---|---|---|---|
|6|/index.html|no|0|default-src|'self'|
|6|/index.html|no|1|script-src|'self'|
|6|/index.html|no|2|object-src|'none'|
|6|/index.html|no|3|base-uri|'self'|
|6|/index.html|no|4|frame-ancestors|'none'|
|9|/case-studies/rag-eval.html|no|0|script-src|'self' 'unsafe-inline' 'unsafe-eval'|
|9|/case-studies/rag-eval.html|no|1|style-src|'self'|
|14|/case-studies/agent-redteam.html|no|0|default-src|'self'|
|14|/case-studies/agent-redteam.html|no|1|script-src|'self'|
|14|/case-studies/agent-redteam.html|no|2|Script-Src|'self' 'unsafe-inline'|
|14|/case-studies/agent-redteam.html|no|3|style-src|'self'|
|14|/case-studies/agent-redteam.html|no|4|base-uri|'self'|
|14|/case-studies/agent-redteam.html|no|5|frame-ancestors|'none'|
|17|/case-studies/llm-judge.html|no|0|default-src|*|
|17|/case-studies/llm-judge.html|no|1|script-src|* 'self'|
|17|/case-studies/llm-judge.html|no|2|object-src|*|
|17|/case-studies/llm-judge.html|no|3|base-uri|'self'|
|17|/case-studies/llm-judge.html|no|4|frame-ancestors|'none'|
|20|/case-studies/prompt-injection.html|no|0|default-src|'self'|
|20|/case-studies/prompt-injection.html|no|1|script-src|'self' data: blob: 'strict-dynamic'|
|20|/case-studies/prompt-injection.html|no|2|object-src|'none'|
|20|/case-studies/prompt-injection.html|no|3|base-uri|'self'|
|20|/case-studies/prompt-injection.html|no|4|frame-ancestors|'none'|
|24|/about.html|yes|0|default-src|'self'|
|24|/about.html|yes|1|script-src|'self'|
|28|/contact.html|no|0|default-src|'self'|
|28|/contact.html|no|1|script-src|'self' 'nonce-rAnd0m' 'unsafe-inline' *.cdn.example.com|
|28|/contact.html|no|2|img-src|http://cdn.example.com|
|28|/contact.html|no|3|font-src|(empty)|
|28|/contact.html|no|4|upgrade-insecure-request|(empty)|
|28|/contact.html|no|5|base-uri|'self'|
|28|/contact.html|no|6|frame-ancestors|'none'|

## Law reference

|law|kind|fires on|
|---|---|---|
|P1|missing_default_src|no default-src at all, so every fetch directive that is absent falls through to 'allow anything' instead of to a guard|
|P2|default_src_universal|default-src itself contains a universal source, so the guard the whole fallback chain bottoms out on is not a guard|
|P3|script_src_universal|a universal source in the script policy lets any origin execute script, which is the whole class of bug a CSP exists to stop|
|P4|script_src_unsafe_eval|'unsafe-eval' opens a string-to-code path; no nonce or hash neutralises it, so it cannot be argued away|
|P5|script_src_unsafe_inline|'unsafe-inline' with no nonce and no hash lets any injected inline script run — the exact payload a CSP is supposed to block|
|P6|duplicate_directive|W3C CSP3 ignores a directive whose name is already in the policy's directive set: the FIRST occurrence wins and the later ones are dead text, so the header reads as a guard it is not|
|P7|script_src_data_or_blob|data: or blob: in the script policy is a same-policy bypass: the payload is attacker-authored yet matches an allowed scheme|
|P8|object_src_universal|a universal source in object-src re-opens the plugin/embed sink that object-src 'none' exists to close|
|P9|frame_ancestors_missing|no frame-ancestors, so the page can be framed; frame-ancestors is a NON-fetch directive and default-src does NOT cover it|
|P10|base_uri_missing|no base-uri, so an injected <base> retargets every relative URL on the page; base-uri is a NON-fetch directive and default-src does NOT cover it|
|P11|strict_dynamic_inert|'strict-dynamic' with no nonce and no hash is inert, and worse, it makes the browser ignore the host allowlist beside it — so the directive is weaker than it reads|
|E0|entry_incomplete|one finding per line naming EVERY reason it could not be read|
|R0|not_a_csp_header_log|the file yielded no line carrying a known CSP directive; exit 1|

## Advisory reference

|id|kind|raises on|
|---|---|---|
|A1|unsafe_inline_ignored_by_nonce|'unsafe-inline' beside a nonce or hash is ignored per spec — but it re-opens the page the moment the nonce is dropped, so delete it|
|A2|host_wildcard_source|a *.host source is broad but scoped; it is not universal and does not fire a law|
|A3|http_scheme_source|an http:// source: CSP3 matches insecure schemes to their secure variants, so http://example.com:80 also allows https:// — the intent is ambiguous|
|A4|mixed_case_directive_name|directive names are case-insensitive, so a mixed-case name is legal — and it is the classic way a duplicate slips past a human reader|
|A5|report_only_policy|Content-Security-Policy-Report-Only enforces nothing: every law still fires, but the browser only reports|
|A6|empty_source_list|a directive with no sources means 'none', not 'unrestricted' — the inverse trap, and it silently blocks the resource|
|A7|unknown_directive|not a known CSP3 directive name; a typo is dropped by the browser with no error, so the guard the author meant to write is absent|

<!-- _schema: l3-portfolio/csp-directive-lint/v1 -->
