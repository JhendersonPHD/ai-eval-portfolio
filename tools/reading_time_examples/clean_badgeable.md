## Context

This draft is long enough to earn a real reading-time badge at the default
two-hundred-and-thirty words per minute, and it exercises every markup form
the estimator has to price: headings, bullets, an ordered marker, a table, an
inline code span, an inline link, a reference link, a footnote and an image.

- bullets are not words
- the dash never reaches the count

1. ordered markers likewise

| Metric | Before | After |
|--------|-------:|------:|
| p95 ms | 840 | 310 |

Inline `pytest -q` spans read as prose. A [reference link][spec] reads as its
text, and an [inline link](https://example.com/a/b/c) reads as its text too.
A footnote marker[^a] is not a word, but its definition is read.

![pipeline diagram](pipeline.png)

<!-- an HTML comment is not prose: the reader never sees these words -->

[^a]: one two three four
[spec]: https://example.com/spec

## Method

The estimator separates prose words from fenced-code words so a listing can be
reported as code-dominant rather than silently inflating the badge. Image time
follows the published descending curve, so a gallery-heavy draft is priced by
what a reader does with the pictures rather than by the pixels on the page.
Two hundred and thirty words per minute is the midpoint of the adult band the
sibling card auditor already publishes, which keeps the two tools in agreement
on any document that is pure prose. Every number in the rendered report is
derived from the source Markdown, with no clock and no network, so two runs on
the same draft produce byte-identical output and a reviewer can diff them.
