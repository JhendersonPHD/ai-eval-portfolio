# img alt quality in context audit

Schema `ai-eval-portfolio/img-alt-context/v1` · root `.` · strict advisories `False` · top `40`

## Census

| metric | value |
|---|---|
| files_scanned | 314 |
| files_with_img | 39 |
| img_elements | 152 |
| img_in_script_skipped | 1 |
| anchors | 2458 |
| unterminated_anchors | 0 |
| img_only_anchors | 12 |
| figures | 156 |
| alt_missing | 3 |
| alt_empty | 8 |
| alt_generic | 19 |
| alt_present | 141 |
| aria_hidden_or_presentational | 0 |
| aria_label_on_img | 0 |
| e1_link_unnamed | 1 |
| e2_aria_label_conflict | 0 |
| e3_generic_in_link | 1 |
| a1_hidden_with_name | 0 |
| a2_figcaption_dup | 4 |
| a3_title_only | 0 |

## Errors (1)

| path | line | law | id/class | detail |
|---|---|---|---|---|
| fixtures/accessibility/bad.html | 16 | E1_link_unnamed_by_image_only | /w | <a href='/w'> has no text content, no aria-label and no aria-labelledby, and its only content is an image - every image inside is decorative (empty alt, aria-hidden or role=presentation), so the link exposes NO accessible name (WCAG 2.4.4 Link Purpose: In Context) |

## Advisories (5)

| path | line | law | id/class | detail |
|---|---|---|---|---|
| fixtures/accessibility/good.html | 19 | E3_link_named_by_generic_alt | /y | this <a href='/y'> is named only by an image whose alt is redundant prefix ("image of"-style): the role is announced, so the LINK is announced with that noise. check_alt_text_quality.py Q5/Q7/Q4 own the content law on the alt itself; this is the link-purpose consequence, which they do not see |
| site/live-3toad-moe-kv-slo.html | 130 | A2_alt_duplicates_figcaption | media/charts/moe-kv-slo-eval/charts/char | alt restates its own figcaption ('CS 31 — concurrency curve: aggregate throughput vs TTFT tail'), so the same sentence is announced twice - the caption already carries the description, so the alt should be empty or complementary |
| site/live-3toad-moe-kv-slo.html | 141 | A2_alt_duplicates_figcaption | media/charts/moe-kv-slo-eval/charts/char | alt restates its own figcaption ('CS 31 — long-context scaling: prefill TTFT grows with depth '), so the same sentence is announced twice - the caption already carries the description, so the alt should be empty or complementary |
| site/live-3toad-moe-kv-slo.html | 151 | A2_alt_duplicates_figcaption | media/charts/moe-kv-slo-eval/charts/char | alt restates its own figcaption ('CS 31 — MTP acceptance: fixed-harness ceiling vs live gauge '), so the same sentence is announced twice - the caption already carries the description, so the alt should be empty or complementary |
| site/otel-genai-trace-silent-zombie.html | 189 | A2_alt_duplicates_figcaption | media/charts/otel-genai-trace-eval/chart | alt restates its own figcaption ('CS 32 — stall detector: injected-fault recall, per-rule find'), so the same sentence is announced twice - the caption already carries the description, so the alt should be empty or complementary |

Laws: E1_link_unnamed_by_image_only · E2_img_aria_label_conflicts_with_alt · E3_link_named_by_generic_alt · A1_img_aria_hidden_carries_name · A2_alt_duplicates_figcaption · A3_title_only_image_name. Overlap disclosed: scripts/check_alt_text_quality.py (alt-text-quality/v1) owns Q1 alt_missing, Q2/Q3 length, Q4 redundant prefix, Q5 alt_is_filename, Q6 duplicate, Q7 placeholder, D1, P1-P3, M1-M3; scripts/check_alt_coverage.py owns the strict coverage floor; scripts/check_accessibility_labels.py (W326) owns alt presence. This CLI owns the CONTEXT/CONFLICT axis (link naming, aria-label precedence, aria-hidden discard, figcaption duplication, title-only fallback) and re-emits no page-level content law as an error. References: https://www.w3.org/WAI/WCAG22/Understanding/link-purpose-in-context.html · https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-label · https://www.w3.org/TR/accname-1.2/ · https://webaim.org/articles/guidelines/
