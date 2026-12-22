# JSON-LD field check — `ops/qa/jsonld_fixture`

2 page(s) scanned; 8 finding(s).

Summary: canonical_mismatch x1, faq_question_missing_name x1, jsonld_invalid x1, jsonld_no_type x1, missing_context x1, missing_key x3

| Pri | Kind | Page | Line | Found | Fix |
|-----|------|------|------|-------|-----|

| P1 | jsonld_invalid | bad.html | 6 | {oops  -- not valid JSON: trailing comment style | block must parse as JSON (no trailing commas, double-quoted keys) |
| P1 | jsonld_no_type | bad.html | 9 | {"@context": "https://schema.org", "name": "typed nowhere"} | add "@type" (e.g. "TechArticle") to every top-level object |
| P1 | canonical_mismatch | bad.html | 24 | canonical=https://example.com/wrong.html vs url/@id=https://example.com/real.html | make <link rel=canonical> equal one of the ld+json url/@id values (exact string) |
| P2 | missing_key | bad.html | 12 | Service.description | add "description" (required for Service) |
| P2 | missing_key | bad.html | 12 | Service.provider | add "provider" (required for Service) |
| P2 | faq_question_missing_name | bad.html | 15 | Question #2 name/acceptedAnswer.text | each Question needs name + acceptedAnswer.text |
| P2 | missing_key | bad.html | 21 | Person.name | add "name" (required for Person) |
| P3 | missing_context | bad.html | 21 | @context=None | add "@context": "https://schema.org" to the top-level object |
