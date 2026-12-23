# Table Unit Alignment Audit — table_unit_alignment_example.md

`tools/check_table_unit_alignment.py` — schema `l3-portfolio/table-unit-alignment/v1` — exit contract 0 clean / 2 findings / 1 error

## Summary

- Files scanned: 1
- Tables found: 2 (7 columns judged)
- Findings: 4 | Advisories: 2
- Verdict: FINDINGS

## Findings

| # | File | Line | Column | Law | Detail |
|---:|---|---:|---|---|---|
| 1 | tools/table_unit_alignment_example.md | 17 | Latency | U1_mixed_time_scales | mixes time scales ['ms', 's'] at rows [17, 18, 19, 20] |
| 2 | tools/table_unit_alignment_example.md | 17 | Model size | U2_mixed_storage_scales | mixes storage scales ['gb', 'mb'] at rows [17, 18, 19, 20] |
| 3 | tools/table_unit_alignment_example.md | 17 | Accuracy | U3_percent_decimal_mix | 3 percent cell(s) vs 1 bare numeric cell(s) at rows [17, 18, 19, 20] |
| 4 | tools/table_unit_alignment_example.md | 20 | — | W1_row_width_drift | row has 4 cell(s); header has 5 |

## Advisories

| # | File | Line | Law | Detail |
|---:|---|---:|---|---|
| 1 | tools/table_unit_alignment_example.md | 17 | A1_column_width_drift | cell display widths span 1-5 code points (spread 4, median 3) |
| 2 | tools/table_unit_alignment_example.md | 24 | A2_table_without_delimiter | pipe block of 2+ lines has no GFM delimiter row; block not judged |

## Tables scanned

| File | Header line | Columns | Data rows | Header |
|---|---:|---:|---:|---|
| tools/table_unit_alignment_example.md | 8 | 4 | 2 | Benchmark, Latency, Model size, Accuracy |
| tools/table_unit_alignment_example.md | 15 | 5 | 4 | Benchmark, Latency, Model size, Accuracy, Tokens |

