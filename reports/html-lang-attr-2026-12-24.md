# HTML ``lang`` attribute audit

- schema: `l3-portfolio/html-lang-attr/v1`
- root: `site`
- pages scanned: 89 (88 judged, 1 fragment(s) not judged)
- page defaults declared: 88
- errors: 0   advisories: 1   rc: 0

Read-only WCAG SC 3.1.1 gate: every page declares a non-empty, RFC 5646-valid language on ``<html>`` (H57 / ACT b5c3f8), and every ``lang``/``xml:lang`` in the corpus conforms to BCP 47 (H58).

## Page-default language census

|lang|pages|
|---|---|
|`en`|88|

## Laws

|code|rule|severity|count|
|---|---|---|---|
|`L1`|`missing_page_lang`|error|0|
|`L2`|`empty_page_lang`|error|0|
|`L3`|`invalid_bcp47_tag`|error|0|
|`L4`|`xmllang_conflict`|error|0|
|`L5`|`multiple_html_elements`|error|0|
|`A1`|`fragment_not_judged`|advisory|1|
|`A2`|`body_lang_hint`|advisory|0|
|`A3`|`undefined_language_default`|advisory|0|

## Errors

|code|page|line|value|detail|
|---|---|---|---|---|

## Advisories

|code|page|line|value|detail|
|---|---|---|---|---|
|`A1`|`page.html`|-|`-`|no <html> element — SC 3.1.1 page default not judged (fragment)|

## Verdict

No errors. 1 advisory finding(s); rc stays 0.
