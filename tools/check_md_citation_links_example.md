# Case Study: Hybrid Retrieval Latency Cut (synthetic fixture)

**Status:** fixture for `tools/check_md_citation_links.py`. Every defect below
is planted deliberately and documented inline; nothing here is real telemetry.

## Context

The p95 fell 62%[^telemetry] after the index swap, as the [hybrid index
note][hybrid] records. The intervention is described in [Intervention](#intervention).

## Intervention

Swap the flat index for a **hybrid** BM25 + dense index. Results[^telemetry]
held at nDCG@10 per the [eval harness][harness].

## Results

Two tables with the same heading name, which is advisory A2 territory.

## Results

The second `## Results` above is a duplicate heading; a link to it must be
written `#results-1`, not `#results`.

## Dead Citations

- Undefined footnote: a claim[^orphan] with no note.
- Undefined reference: see [the missing note][nowhere].
- Dead internal anchor: see [the removed section](#appendix-gone).

## Documented Syntax (must NOT be flagged)

```markdown
Broken[^inside-fence] and [x][inside-fence] and [y](#inside-fence).
```

Inline spans stay literal too: `[^inline]` and `[z][inline]`.

[^telemetry]: VexPivot CS-14 telemetry, 2026-Q3.
[^telemetry]: Second copy of the same note — F1, dead text.
[^unused-note]: Defined but never referenced — advisory F3.

[hybrid]: https://example.com/hybrid "Hybrid index note"
[hybrid]: https://example.com/hybrid-again
[harness]: https://example.com/harness
[unused-ref]: https://example.com/unused

<a id="deep-dive"></a>

The explicit anchor above is reachable as [Deep Dive](#deep-dive).
