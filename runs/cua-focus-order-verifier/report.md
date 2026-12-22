# CUA focus-order path verifier

census: nodes 10 · headings 4 · focusable 6 · tab stops 7 (unique 5) · cycles 2 · traps 1 · heading skips 1 · unreached focusable 1 · escape hatches 1 · verdict **FAIL**

## Focus traps

| rank | start_pos | end_pos | length | cycle |
|---|---|---|---|---|
| 1 | 0 | 3 | 4 | n05 &gt; n06 &gt; n08 &gt; n05 |

## Skipped headings

| rank | from_id | from_level | to_id | to_level | skipped_levels |
|---|---|---|---|---|---|
| 1 | hd02 | 2 | hd03 | 4 | 3 |

schema l3-portfolio/cua-focus-order-verifier/v1 · 10 node rows
