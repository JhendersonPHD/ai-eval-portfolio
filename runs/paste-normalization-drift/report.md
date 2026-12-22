# CUA paste-normalization drift report — Wave 290

_Generated 2026-12-22T22:24:30+00:00 from `cua_paste_normalization_drift_example.jsonl` — schema `l3-portfolio/paste-normalization-drift/v1`._

## Summary

3 records across 2 sources (12 paste checks); overall clean ratio 66.7% (8/12), whitespace drift 1, newline drift 1, unicode drift 1, mangled 1; budget clean ratio >= 75.0% and mangled == 0.

## Per-source census

| source | records | checks | clean | clean ratio | ws drift | nl drift | uni drift | mangled | all records within |
|---|---|---|---|---|---|---|---|---|---|
| plain_textarea | 2 | 8 | 5 | 62.5% | 0 | 1 | 1 | 1 | NO |
| rich_text_editor | 1 | 4 | 3 | 75.0% | 1 | 0 | 0 | 0 | yes |

## Per-record detail

| record | source | checks | clean | clean ratio | ws drift | nl drift | uni drift | mangled | within budget |
|---|---|---|---|---|---|---|---|---|---|
| r2 | plain_textarea | 4 | 1 | 25.0% | 0 | 1 | 1 | 1 | NO |
| r3 | plain_textarea | 4 | 4 | 100.0% | 0 | 0 | 0 | 0 | yes |
| r1 | rich_text_editor | 4 | 3 | 75.0% | 1 | 0 | 0 | 0 | yes |

**VERDICT: FAIL** — r2 clean ratio 0.25 < 0.75; r2 mangled 1 > 0.

## Over-budget records

- **r2** (plain_textarea): clean ratio 25.0% vs min 75.0%; 1 mangled check(s).

## Laws

- ORDER: records by (source_id, record_id); sources alphabetical; input line order irrelevant.
- CLASSIFY (first match wins): CLEAN pasted == expected; NEWLINE equal after \r\n -> \n on both sides; WHITESPACE token-identical under split/join (str.split() treats NBSP as whitespace, so NBSP drift lands HERE ahead of unicode); UNICODE NFKC-equal; MANGLED otherwise.
- BUDGET: per record: within iff clean_ratio >= 0.75 AND mangled == 0 (boundaries PASS; drift classes tolerated, mangled fatal).
- VERDICT: PASS iff EVERY record within budget; one reason per failed record-law, records sorted.
- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate record_id, missing/blank/non-str source_id, empty checks, kind outside (whitespace, newline, unicode, mangled), source/expected/pasted non-str (empty strings allowed).
- GATE: --fail-on-clean-ratio N -> rc 4 when ANY record clean_ratio < N (LOW rate fires); N < 0 -> rc 3; rc 4 precedes the verdict rc.
- DETERMINISM: two runs are byte-identical; the --json envelope carries md_sha256 bound to the MD bytes.
- ZERO-HTTP: no URL scheme anywhere in this report.

## Citations (verified live via search_hub; scheme-less by law)

- developer.mozilla.org Clipboard API (paste, read/write clipboard)
- developer.mozilla.org ClipboardEvent.clipboardData (DataTransfer get/set text)
- w3.org/TR/clipboard-apis (clipboard operations spec)
- devtoolshub.net LF vs CRLF line endings
- liveparse.com why hashes differ: UTF-8, newlines and unicode
- toolbook.io whitespace & newline remover
- thetexttool.com kana width converter (fullwidth/halfwidth forms)
